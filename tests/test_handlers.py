import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from signalmail.config import Settings
from signalmail.handlers import SignalMessageHandler
from signalmail.jsonrpc_client import SignalRpcError, SignalRpcResponseError


def make_settings(**overrides):
    values = {
        "signal_number": "+999", "mail_from": "sender@example.com",
        "mail_subject": "Subject", "recipients": "recipient@example.com",
        "smtp_server": "smtp.example.com", "smtp_user": "user",
        "smtp_password": "password", "delete_attachments": False,
        "signal_settings_path": "/tmp", "body_heading": "From {senderName} ({senderId})",
        "quote_heading": "Reply to {quotedAuthorName}", "time_format": "%Y",
    }
    values.update(overrides)
    return Settings(**values)


class Client:
    def __init__(self):
        self.sent = []
        self.names = {"+456": "Quoted"}
        self.updated = []

    def contact_name(self, number):
        return self.names.get(number, "")

    def set_contact_name(self, number, name):
        self.updated.append((number, name))
        self.names[number] = name

    def send_message(self, recipient, message, attachment):
        self.sent.append((recipient, message, attachment))


def event(data, sender="+123", account="+999"):
    return {
        "account": account,
        "envelope": {
            "timestamp": 1630000000000, "sourceNumber": sender,
            "sourceName": "Sender", "dataMessage": data,
        },
    }


class MessageHandlerTests(unittest.TestCase):
    def setUp(self):
        self.forwarded = []
        self.client = Client()

    def handler(self, **settings):
        handler = SignalMessageHandler(
            make_settings(**settings),
            email_sender=lambda settings, message, attachments, **kwargs: self.forwarded.append(
                (settings, message, attachments, kwargs)
            ),
        )
        handler.signal_client = self.client
        return handler

    def test_message_quote_mentions_group_and_placeholders(self):
        handler = self.handler(
            contacts=(("+123", "Known sender"),), headers=(("X-Group", "{groupId}"),),
            mail_from='"{senderName}" <sender@example.com>',
            mail_subject="From {senderName} in {groupName}",
        )
        handler.handle_event(event({
            "timestamp": 1630000000000, "message": "😀 hello\ufffc!",
            "mentions": [{"number": "+456", "start": 8, "length": 1}],
            "groupInfo": {"groupId": "Z3JvdXA=", "groupName": "Test group", "type": "DELIVER"},
            "quote": {"id": 42, "authorNumber": "+456", "text": "question"},
        }))
        settings, body, attachments, kwargs = self.forwarded[0]
        self.assertIn("Known sender (+123)", body)
        self.assertIn("😀 hello@+456 (Quoted)!", body)
        self.assertIn("Reply to Quoted\n> question", body)
        self.assertEqual(kwargs["headers"], {"X-Group": "Z3JvdXA="})
        self.assertEqual(settings.mail_subject, "From Known sender in Test group")
        self.assertEqual(settings.mail_from, '"Known sender" <sender@example.com>')
        self.assertEqual(attachments, [])
        self.assertEqual(self.client.updated, [("+123", "Known sender")])

    def test_contacts_and_avatar_with_no_message_body(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "attachments"
            path.mkdir()
            (path / "avatar.png").write_bytes(b"avatar")
            handler = self.handler(signal_settings_path=directory)
            handler.handle_event(event({
                "message": None,
                "contacts": [
                    {"name": {"given": "Alice", "family": "Example", "nickname": "Ali"},
                     "organization": "Example Inc",
                     "phone": [{"value": "+111", "type": "MOBILE", "label": None}],
                     "email": [{"value": "a@example.com", "type": "CUSTOM", "label": "Work"}],
                     "address": [{"city": "Town", "postcode": "123", "type": "HOME"}],
                     "avatar": {"isProfile": True, "attachment": {"id": "avatar.png", "filename": None,
                                                "contentType": "image/png", "size": None}}},
                    {"name": {"given": "Bob"}},
                ],
            }))
            body, attachments = self.forwarded[0][1:3]
            for value in ("Alice", "Example Inc", "+111", "a@example.com", "Work",
                          "Town", "Postal code: 123", "Bob", "Avatar: profile photo",
                          "Email (CUSTOM, Work)"):
                self.assertIn(value, body)
            self.assertEqual(attachments[0]["file"], str(path / "avatar.png"))
            self.assertEqual(attachments[0]["size"], 6)

    def test_poll_notifications_do_not_require_poll_state(self):
        handler = self.handler(autoreply="reply")
        handler.handle_event(event({"pollCreate": {
            "question": "When?", "allowMultiple": True, "options": ["Today", "Tomorrow"],
        }}))
        handler.handle_event(event({"pollVote": {
            "authorNumber": "+456", "targetSentTimestamp": 100,
            "optionIndexes": [0, 1], "voteCount": 2,
        }}))
        handler.handle_event(event({"pollTerminate": {"targetSentTimestamp": 100}}))
        self.assertIn("Poll: When?\n0. Today\n1. Tomorrow", self.forwarded[0][1])
        self.assertIn("Multiple choices: yes", self.forwarded[0][1])
        self.assertIn("Selected option indexes (zero-based): 0, 1", self.forwarded[1][1])
        self.assertIn("poll timestamp: 100", self.forwarded[2][1])
        self.assertEqual(self.client.sent, [("+123", "reply", "")])

    def test_account_exclusion_and_non_message_events(self):
        handler = self.handler(exclude=(("+123", ""),))
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            handler.handle_event(event({"message": "not mine"}, account="+111"))
        self.assertIn("Ignoring notifications for account +111", errors.getvalue())
        handler.handle_event(event({"message": "excluded"}))
        handler.handle_event({"account": "+999", "envelope": {"receiptMessage": {}}})
        self.assertEqual(self.forwarded, [])
        self.assertEqual(self.client.updated, [])

    def test_attachment_metadata_and_deletion(self):
        with tempfile.TemporaryDirectory() as directory:
            attachment_dir = Path(directory) / "attachments"
            attachment_dir.mkdir()
            path = attachment_dir / "id.jpg"
            path.write_bytes(b"data")
            handler = self.handler(signal_settings_path=directory, delete_attachments=True)
            handler.handle_event(event({"attachments": [{
                "id": "id.jpg", "filename": "photo.jpg", "contentType": "image/jpeg", "size": 4,
            }]}))
            self.assertEqual(self.forwarded[0][2][0]["fileName"], "photo.jpg")
            self.assertFalse(path.exists())
            with self.assertRaises(SignalRpcError):
                handler.handle_event(event({"attachments": [{"id": "../secret"}]}))

    def test_contact_update_failure_is_reported_without_losing_message(self):
        handler = self.handler(contacts=(("+123", "Alice"),))
        def fail(number, name):
            raise SignalRpcResponseError("unregistered")
        self.client.set_contact_name = fail
        with contextlib.redirect_stderr(io.StringIO()) as errors:
            handler.handle_event(event({"message": "hello"}))
        self.assertIn("unregistered", errors.getvalue())
        self.assertIn("hello", self.forwarded[0][1])


if __name__ == "__main__":
    unittest.main()
