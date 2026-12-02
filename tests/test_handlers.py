import unittest

from signalmail.config import Settings
from signalmail.handlers import SignalMessageHandler


def make_settings(**overrides):
    values = {
        "api_v2": False,
        "debug": False,
        "autoreply": "",
        "autoattach": "",
        "contacts": (("+123", "Known sender"),),
        "send_mail": True,
        "delete_attachments": False,
        "signal_settings_path": "/tmp",
        "mail_from": "sender@example.com",
        "mail_subject": "Subject",
        "recipients": "recipient@example.com",
        "smtp_server": "smtp.example.com",
        "smtp_user": "user",
        "smtp_password": "password",
        "signal_number": "+999",
        "signal_name": "",
        "body_heading": "From {senderName} ({senderId})",
        "quote_heading": "Reply to {quotedAuthorName}",
        "mail_signature": "",
        "time_format": "%Y",
        "exclude": (),
        "headers": (),
    }
    values.update(overrides)
    return Settings(**values)


class MessageHandlerTests(unittest.TestCase):
    def test_legacy_message_is_normalized_and_forwarded(self):
        forwarded = []
        handler = SignalMessageHandler(
            make_settings(),
            dbus_connector=lambda settings: None,
            email_sender=lambda settings, message, attachments, **kwargs: forwarded.append(
                (message, attachments, kwargs)
            ),
        )

        handler.msg_rcv(1630000000000, "+123", "", "hello", [])

        self.assertEqual(len(forwarded), 1)
        self.assertIn("Known sender (+123)", forwarded[0][0])
        self.assertIn("hello", forwarded[0][0])
        self.assertEqual(forwarded[0][1], [])

    def test_mentions_are_expanded_using_contact_names(self):
        class SignalClient:
            def getContactName(self, number):
                return "Mentioned"

        forwarded = []
        handler = SignalMessageHandler(
            make_settings(contacts=()),
            dbus_connector=lambda settings: SignalClient(),
            email_sender=lambda settings, message, attachments, **kwargs: forwarded.append(
                (message, kwargs)
            ),
        )

        handler.msg_rcv_v2(
            1630000000000,
            "+123",
            "",
            "hello\ufffc!",
            {"mentions": [("+456", 5, 1)]},
        )

        self.assertIn("hello@+456 (Mentioned)!", forwarded[0][0])

    def test_legacy_callbacks_are_ignored_after_api_v2_callback(self):
        forwarded = []
        handler = SignalMessageHandler(
            make_settings(),
            dbus_connector=lambda settings: None,
            email_sender=lambda settings, message, attachments, **kwargs: forwarded.append(
                message
            ),
        )
        handler.msg_rcv_v2(1630000000000, "+123", "", "v2", {})
        handler.msg_rcv(1630000000000, "+123", "", "legacy", [])

        self.assertEqual(len(forwarded), 1)

    def test_excluded_sender_is_not_forwarded(self):
        forwarded = []
        handler = SignalMessageHandler(
            make_settings(exclude=(("+123", "ignored"),)),
            dbus_connector=lambda settings: None,
            email_sender=lambda settings, message, attachments, **kwargs: forwarded.append(
                message
            ),
        )

        handler.msg_rcv_v2(1630000000000, "+123", "", "ignored", {})

        self.assertEqual(forwarded, [])

    def test_quote_and_headers_use_configured_placeholders(self):
        class SignalClient:
            def getContactName(self, number):
                return {"+123": "Sender", "+456": "Quoted"}[number]

            def getGroupName(self, group_id):
                return "Test group"

        forwarded = []
        handler = SignalMessageHandler(
            make_settings(
                body_heading="At {timestamp}: {senderName}",
                quote_heading="{quotedAuthorName} wrote",
                mail_signature="Sent by {senderId}",
                headers=(("X-Sender", "{senderName}"),),
                contacts=(),
                mail_from='"{senderName}" <sender@example.com>',
                mail_subject='Signal message from "{senderName}" in {groupName}',
            ),
            dbus_connector=lambda settings: SignalClient(),
            email_sender=lambda settings, message, attachments, **kwargs: forwarded.append(
                (message, kwargs["headers"], settings)
            ),
        )

        handler.msg_rcv_v2(
            1630000000000,
            "+123",
            b"group",
            "answer",
            {"quote": {"text": "question", "author": "+456", "id": 42}},
        )

        body, headers, settings = forwarded[0]
        self.assertIn("Sender", body)
        self.assertIn("Quoted wrote\n> question", body)
        self.assertIn("Sent by +123", body)
        self.assertEqual(headers, {"X-Sender": "Sender"})
        self.assertEqual(settings.mail_from, '"Sender" <sender@example.com>')
        self.assertEqual(
            settings.mail_subject, 'Signal message from "Sender" in Test group'
        )
        self.assertEqual(
            handler.settings.mail_subject,
            'Signal message from "{senderName}" in {groupName}',
        )
