import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from signalmail.email import send_email


class FakeSMTP:
    def __init__(self, host, port, timeout):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.sent = None

    def starttls(self):
        pass

    def login(self, username, password):
        self.credentials = (username, password)

    def sendmail(self, sender, recipients, message):
        self.sent = (sender, recipients, message)

    def quit(self):
        self.closed = True


class SendEmailTests(unittest.TestCase):
    def test_composes_and_sends_mail_with_attachment(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            attachment_dir = Path(temporary_directory) / "attachments"
            attachment_dir.mkdir()
            (attachment_dir / "blob").write_bytes(b"attachment")
            settings = SimpleNamespace(
                mail_from="sender@example.com",
                recipients="one@example.com,two@example.com",
                mail_subject="Subject",
                attachment_path=str(attachment_dir) + "/",
                debug=False,
                max_attachment_size=1,
                smtp_server="smtp.example.com",
                smtp_port=2525,
                smtp_user="smtp-user",
                smtp_password="smtp-password",
            )
            attachment = (
                "text/plain",
                "notes.txt",
                "blob",
                str(len(b"attachment")),
            )
            smtp_clients = []

            def smtp_factory(host, port, timeout):
                client = FakeSMTP(host, port, timeout)
                smtp_clients.append(client)
                return client

            send_email(
                settings,
                "Message body",
                [attachment],
                headers={"X-Test": "present"},
                smtp_factory=smtp_factory,
            )

        client = smtp_clients[0]
        self.assertEqual(client.host, "smtp.example.com")
        self.assertEqual(client.port, 2525)
        self.assertEqual(
            client.sent[:2],
            (
                "sender@example.com",
                ["one@example.com", "two@example.com"],
            ),
        )
        self.assertIn("Message body", client.sent[2])
        self.assertIn("filename=\"notes.txt\"", client.sent[2])
        self.assertIn("X-Test: present", client.sent[2])
        self.assertTrue(client.closed)
