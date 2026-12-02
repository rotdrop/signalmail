import unittest
from types import SimpleNamespace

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
        "attachment_path": "/tmp/attachments/",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class MessageHandlerTests(unittest.TestCase):
    def test_legacy_message_is_normalized_and_forwarded(self):
        forwarded = []
        handler = SignalMessageHandler(
            make_settings(),
            dbus_connector=lambda settings: None,
            email_sender=lambda settings, message, attachments: forwarded.append(
                (message, attachments)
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
            email_sender=lambda settings, message, attachments: forwarded.append(
                message
            ),
        )

        handler.msg_rcv_v2(
            1630000000000,
            "+123",
            "",
            "hello\ufffc!",
            [("+456", 5, 1)],
            [],
        )

        self.assertIn("hello@Mentioned!", forwarded[0])

    def test_legacy_callbacks_are_ignored_after_api_v2_callback(self):
        forwarded = []
        handler = SignalMessageHandler(
            make_settings(),
            dbus_connector=lambda settings: None,
            email_sender=lambda settings, message, attachments: forwarded.append(
                message
            ),
        )
        handler.msg_rcv_v2(1630000000000, "+123", "", "v2", [], [])
        handler.msg_rcv(1630000000000, "+123", "", "legacy", [])

        self.assertEqual(len(forwarded), 1)
