from sources import facebook
from monitor import update, report, cfg, form, agencies, disabled
from datetime import datetime
from zoneinfo import ZoneInfo
from email.message import EmailMessage
from pathlib import Path
from cryptography.fernet import Fernet
import base64,hashlib
import subprocess, os, json, ssl, smtplib, sys, time, copy


def collect(state, today, modules):
    review = []
    status = []
    for mod in modules:
        try:
            candidate = copy.deepcopy(state)
            n, reasons = update(candidate, mod, list(mod.collect()), today)
            counts = candidate.setdefault("counts", {})
            if counts.get(mod.name, 0) and not n:
                status.append(mod.name + " ALERT · zero after previous inventory")
            counts[mod.name] = max(n, counts.get(mod.name, 0))
            state.update(candidate)
            review.extend(reasons)
            status.append(f"{mod.name} · {n} unique source IDs")
        except Exception as e:
            status.append(mod.name + " ERROR · scan discarded · " + type(e).__name__)
    for mod in disabled:
        status.append(mod.name + " · skipped · " + mod.skip)
    for s in status:
        if not s.startswith("Form"): print(s)
    status.extend(facebook.summary(state,today,any(s.startswith("Form ·") for s in status)))
    return report(state, today, status, review)


def cipher():
    secret=os.environ['CRUZ_HISTORY_KEY'].encode()
    if len(secret)<32:raise ValueError()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(secret).digest()))

def history():
    f=Path('history.enc')
    return json.loads(cipher().decrypt(f.read_bytes())) if f.exists() else {}

def persist(state, encrypted=True):
    files=[]
    if encrypted:
        Path("history.enc").write_bytes(cipher().encrypt(json.dumps(state).encode()))
        files.append("history.enc")
    if state.get("reserved"):
        Path("last-scheduled.txt").write_text(state["reserved"])
        files.append("last-scheduled.txt")
    if not files: return

    def git(*args):
        subprocess.run(["git", *args], check=True)

    git("add", *files)
    if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode:
        git(
            "-c",
            "user.name=rent-monitor",
            "-c",
            "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit",
            "-qm",
            "Save sanitized rent observations",
        )
        for i in range(3):
            try:
                git("push", "origin", "HEAD:main")
                break
            except subprocess.CalledProcessError:
                if i == 2:
                    raise
                time.sleep(4)


def deliver(day, body, csv):
    msg = EmailMessage()
    msg["From"] = os.environ["GMAIL_USER"]
    msg["To"] = os.environ[cfg["recipient_secret"]]
    msg["Subject"] = "La Cruz rent report - " + day
    msg.set_content(body)
    msg.add_attachment(
        csv.encode("utf-8-sig"), maintype="text", subtype="csv", filename="active.csv"
    )
    if len(msg["To"].addresses)!=1: raise ValueError("One recipient required")
    if not os.getenv("GMAIL_APP_PASSWORD"):
        sys.path.append(str(Path(__file__).resolve().parent.parent))
        from gmail_api import Gmail
        auth = {k:os.environ["GMAIL_"+k.upper()].strip() for k in ("client_id","client_secret","refresh_token")}
        client=Gmail(json.dumps(auth))
        client.send_message(msg,[msg["To"].addresses[0].addr_spec])
        client.close()
        return
    for i in range(3):
        submitting = False
        try:
            with smtplib.SMTP_SSL(
                "smtp.gmail.com", 465, timeout=35, context=ssl.create_default_context()
            ) as smtp:
                smtp.login(
                    msg["From"], os.environ["GMAIL_APP_PASSWORD"].replace(" ", "")
                )
                submitting = True
                smtp.send_message(msg)
                return
        except smtplib.SMTPResponseException as e:
            if i == 2 or not 400 <= e.smtp_code < 500:
                raise
        except OSError:
            if submitting or i == 2:
                raise
        time.sleep(3 ** (i + 1))


def run(mode):
    if mode not in ["scheduled", "manual", "preview"]:
        raise ValueError()
    today = datetime.now(ZoneInfo("America/Bogota")).date()
    day = today.isoformat()
    lock=Path("last-scheduled.txt")
    if mode=="scheduled" and lock.exists() and lock.read_text().strip()==day:
        print("Already reserved today")
        return
    encrypted=len(os.getenv("CRUZ_HISTORY_KEY",""))>=32
    try:
        state=history()
    except Exception:
        state={}
        encrypted=False
    if os.getenv('CRUZ_PROPERTIES'):
        cfg['properties']=json.loads(os.environ['CRUZ_PROPERTIES'])
    if mode == "scheduled" and state.get("reserved") == day:
        print("Already reserved today")
        return
    if (mode != "preview" or os.getenv("GITHUB_ACTIONS")) and not all(
        os.getenv(k)
        for k in ("GMAIL_USER", cfg["recipient_secret"])
    ):
        raise RuntimeError("mail settings")

    if os.getenv("GITHUB_ACTIONS") and not os.getenv("GMAIL_APP_PASSWORD") and not all(os.getenv("GMAIL_"+k) for k in ("CLIENT_ID","CLIENT_SECRET","REFRESH_TOKEN")):
        raise RuntimeError("Missing Gmail settings")
    body, csv = collect(state, today, [form, *agencies])
    if mode == "preview" and not os.getenv("GITHUB_ACTIONS"):
        Path("preview.txt").write_text(body)
        Path("active.csv").write_text(csv)
        return
    if mode == "scheduled":
        state["reserved"] = day
    if mode=="preview":
        body="Test preview · no history changes.\n"+body
    if not encrypted:
        body="Snapshot only · encrypted history unavailable. Weekly and daily comparisons disabled. Check CRUZ_HISTORY_KEY.\n"+body
    if not os.getenv("CRUZ_PROPERTIES"):
        body="Property profiles pending · generic criteria only.\n"+body
    if mode!="preview":persist(state,encrypted)
    deliver(day, body, csv)
    print("Gmail accepted report")


if __name__ == "__main__":
    try:
        run(sys.argv[1])
    except Exception as e:
        print("Job failed · check configuration, push and Gmail ·", type(e).__name__)
        sys.exit(1)
