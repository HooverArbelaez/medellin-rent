from email.message import EmailMessage
from pathlib import Path
import smtplib, ssl, time, os, subprocess, json
from bs4 import BeautifulSoup
from core import C
from gmail_api import Gmail


def cloud_oauth():
    config = {
        key: os.getenv("GMAIL_" + key.upper(), "").strip()
        for key in ("client_id", "client_secret", "refresh_token")
    }
    if not any(config.values()):
        return None
    if not all(config.values()):
        raise SystemExit("Set GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET and GMAIL_REFRESH_TOKEN.")
    return json.dumps(config)


def deliver():
    day = Path("day.txt").read_text()
    user = os.environ[C["sender"]].strip()
    recipients = [
        a.strip()
        for key in C["recipients"]
        for a in os.environ[key].split(",")
        if a.strip()
    ]
    oauth = cloud_oauth()
    pw = os.getenv("GMAIL_APP_PASSWORD", "").replace(" ", "")
    if not user or not (oauth or pw) or not recipients:
        raise SystemExit("Set sender, recipient and Gmail credentials in Actions secrets.")
    if any(
        a.count("@") != 1 or any(x.isspace() for x in a) for a in [user, *recipients]
    ):
        raise SystemExit("Check sender and recipient secrets.")
    html = Path("report.html").read_text()
    msg = EmailMessage()
    msg["From"] = user
    msg["To"] = recipients[0] if len(recipients) == 1 else "undisclosed-recipients:;"
    msg["Subject"] = "Medellín rent report - " + day
    msg.set_content(BeautifulSoup(html, "html.parser").get_text("\n", strip=True))
    msg.add_alternative(html, subtype="html")
    msg.add_attachment(
        Path("active.csv").read_bytes(),
        maintype="text",
        subtype="csv",
        filename="active-" + day + ".csv",
    )
    if oauth:
        smtp = Gmail(oauth)
    else:
        for n in range(3):
            try:
                smtp = smtplib.SMTP_SSL(
                    "smtp.gmail.com", 465, context=ssl.create_default_context(), timeout=40
                )
                smtp.login(user, pw)
                break
            except smtplib.SMTPAuthenticationError:
                raise SystemExit(
                    "Gmail authentication failed. Check the two secrets."
                ) from None
            except OSError:
                if n == 2:
                    raise SystemExit("Gmail unreachable") from None
                time.sleep(5 * (n + 1))
    # Reserve before DATA. Never retry a send with unknown outcome.
    try:
        Path("pending.json").replace("history.json")

        def git(*args):
            subprocess.run(["git", *args], check=True)

        git("add", "history.json")
        if subprocess.run(["git", "diff", "--cached", "--quiet"]).returncode:
            git("commit", "-m", "Rent observations " + day)
            git("push", "origin", "HEAD")
        if smtp.send_message(msg, to_addrs=recipients):
            raise SystemExit("Some recipients refused")
        print("Gmail accepted the message.")
    finally:
        smtp.close()


if __name__ == "__main__":
    try:
        deliver()
    except Exception as e:
        raise SystemExit(
            "Delivery stopped: "
            + type(e).__name__
            + ". Check Sent before a manual retry."
        ) from None
