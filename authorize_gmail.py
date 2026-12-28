"""One-time local authorization. No secrets written into the project."""
import json
import tkinter as tk
from tkinter import filedialog, messagebox
from google_auth_oauthlib.flow import InstalledAppFlow


def main():
    root = tk.Tk()
    root.withdraw()
    filename = filedialog.askopenfilename(title="Select the Google Desktop client JSON",
                                           filetypes=[("Google credentials", "*.json")])
    if not filename:
        return
    scope = "https://www.googleapis.com/auth/gmail.send"
    with open(filename, encoding="utf-8") as f:
        config = json.load(f)["installed"]
    config["auth_uri"] = "https://accounts.google.com/o/oauth2/v2/auth"
    config["token_uri"] = "https://oauth2.googleapis.com/token"
    flow = InstalledAppFlow.from_client_config({"installed": config}, [scope],
                                               autogenerate_code_verifier=True)
    credentials = flow.run_local_server(host="127.0.0.1", port=0, prompt="consent",
                                        authorization_prompt_message=None, timeout_seconds=300)
    if not credentials.refresh_token or set(credentials.granted_scopes or [scope]) != {scope}:
        raise ValueError()
    secret = json.dumps({k: getattr(credentials, k) for k in
                         ("client_id", "client_secret", "refresh_token")})
    if messagebox.askokcancel("Gmail authorization",
            "Copy the credential to your clipboard? Paste only into the GMAIL_OAUTH_JSON repository secret."):
        root.clipboard_clear()
        root.clipboard_append(secret)
        root.update()
        messagebox.showinfo("Credential copied",
            "Save GMAIL_OAUTH_JSON in GitHub Actions now. Click OK after saving to clear the clipboard.")
        if root.clipboard_get() == secret:
            root.clipboard_clear()
            root.update()
    root.destroy()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Authorization stopped. Check your desktop client and Google consent.") from None
