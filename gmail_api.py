"""Send-only Gmail API transport. Never log credentials or API response bodies."""
import base64
import json
import time
from email.policy import SMTP
import requests

SCOPE = "https://www.googleapis.com/auth/gmail.send"


class Gmail:
    def __init__(self, secret):
        try:
            config = json.loads(secret)
            fields = {k: config[k] for k in ("client_id", "client_secret", "refresh_token")}
            if not all(fields.values()):
                raise ValueError()
        except (ValueError, KeyError, TypeError):
            raise SystemExit("Check Gmail OAuth secrets.") from None
        for i in range(3):
            try:
                r = requests.post("https://oauth2.googleapis.com/token",
                    data=dict(fields, grant_type="refresh_token"),
                    timeout=30, allow_redirects=False)
                if r.status_code == 200:
                    result = r.json()
                    if result.get("scope", SCOPE).split() != [SCOPE]:
                        raise SystemExit("Authorize only Gmail send access.")
                    self.token = result["access_token"]
                    return
                if r.status_code not in (429, 500, 502, 503, 504):
                    raise SystemExit("Gmail authorization failed. Check the web client and renew GMAIL_REFRESH_TOKEN.")
            except (requests.Timeout, requests.ConnectionError):
                pass
            if i < 2:
                time.sleep(5 * (i + 1))
        raise SystemExit("Google token service unavailable.")

    def send_message(self, msg, to_addrs):
        if len(to_addrs) > 1:
            msg["Bcc"] = ", ".join(to_addrs)
        body = base64.urlsafe_b64encode(msg.as_bytes(policy=SMTP)).decode("ascii")
        response = requests.post("https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
            headers={"Authorization": "Bearer " + self.token},
            json={"raw": body}, timeout=60, allow_redirects=False)
        if response.status_code != 200 or not response.json().get("id"):
            raise SystemExit("Gmail API delivery unconfirmed. Check Sent before retrying.")
        return {}

    def close(self):
        self.token = None
