import tempfile
import unittest
from email import policy
from email.parser import Parser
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
    def test_dict_attachment_without_remote_name_is_sent(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "blob"
            path.write_bytes(b"payload")
            settings = SimpleNamespace(
                mail_from="sender@example.com",
                recipients="recipient@example.com",
                mail_subject="Subject",
                attachment_path=temporary_directory,
                debug=False,
                max_attachment_size=1,
                smtp_server="smtp.example.com",
                smtp_port=587,
                smtp_user="user",
                smtp_password="password",
            )
            attachment = {
                "file": str(path),
                "contentType": "text/plain",
                "size": 7,
            }
            for name_metadata in ({}, {"fileName": None}, {"fileName": ""}):
                with self.subTest(name_metadata=name_metadata):
                    client = FakeSMTP("smtp.example.com", 587, 10)
                    send_email(
                        settings,
                        "Message body",
                        [dict(attachment, **name_metadata)],
                        smtp_factory=lambda *args, **kwargs: client,
                    )
                    message = Parser(policy=policy.default).parsestr(client.sent[2])
                    parts = list(message.iter_attachments())
                    self.assertEqual(len(parts), 1)
                    self.assertEqual(parts[0].get_filename(), "blob.txt")
                    self.assertEqual(parts[0].get_payload(decode=True), b"payload")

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
