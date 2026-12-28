import base64
import json
from unittest import TestCase, mock
from email.message import EmailMessage
from gmail_api import Gmail

fixture = json.dumps(dict(client_id="example", client_secret="mock", refresh_token="mock"))


class GmailTests(TestCase):
    @mock.patch("gmail_api.requests.post")
    def test_send(self, post):
        post.side_effect = [mock.Mock(status_code=200, json=lambda: {"access_token": "mock"}),
                            mock.Mock(status_code=200, json=lambda: {"id": "message"})]
        mail = Gmail(fixture)
        msg = EmailMessage()
        msg["To"] = "recipient@example.org"
        msg.set_content("Report")
        msg.add_attachment(b"test", maintype="text", subtype="csv", filename="active.csv")
        self.assertEqual(mail.send_message(msg, [msg["To"]]), {})
        self.assertIn(b"active.csv", base64.urlsafe_b64decode(post.call_args.kwargs["json"]["raw"]))
        self.assertEqual(post.call_count, 2)
        mail.close()
        self.assertIsNone(mail.token)

    @mock.patch("gmail_api.requests.post")
    def test_invalid_grant(self, post):
        post.return_value.status_code = 400
        with self.assertRaises(SystemExit):
            Gmail(fixture)
        self.assertEqual(post.call_count, 1)
