import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from signalmail.config import (
    ConfigurationError,
    apply_overrides,
    load_settings,
)


class LoadSettingsTests(unittest.TestCase):
    def test_loads_required_and_optional_settings(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            (data_dir / "config.ini").write_text(
                "[SIGNAL]\n"
                "signalnumber = +123\n"
                "signalsettingspath = /tmp/signal\n"
                "[MAIL]\n"
                "mailfrom = sender@example.com\n"
                "mailsubject = Signal message\n"
                "addr_list = first@example.com,second@example.com\n"
                "smtpserver = smtp.example.com\n"
                "smtpuser = user\n"
                "smtppassword = password\n"
                "smtpport = 2525\n"
                "max_attachmentsize = 3.5\n"
                "[SWITCHES]\n"
                "debug = yes\n"
                "sendmail = no\n"
                "[CONTACTS]\n"
                "+123 = Known sender\n"
            )

            settings = load_settings(data_dir)

        self.assertEqual(settings.signal_number, "+123")
        self.assertEqual(settings.smtp_port, 2525)
        self.assertEqual(settings.max_attachment_size, 3.5)
        self.assertTrue(settings.debug)
        self.assertFalse(settings.send_mail)
        self.assertEqual(settings.contacts, (("+123", "Known sender"),))
        self.assertEqual(settings.attachment_path, "/tmp/signal/attachments/")

    def test_missing_data_directory_is_created_with_empty_config(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory) / "new-config"

            with self.assertRaisesRegex(ConfigurationError, "is empty"):
                load_settings(data_dir)

            self.assertTrue((data_dir / "config.ini").is_file())

    def test_required_configuration_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            (Path(temporary_directory) / "config.ini").write_text("[SIGNAL]\n")

            with self.assertRaisesRegex(ConfigurationError, "incomplete"):
                load_settings(temporary_directory)

    def test_command_line_overrides_do_not_mutate_settings(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            (data_dir / "config.ini").write_text(
                "[SIGNAL]\nsignalnumber = +123\n"
                "[MAIL]\nmailfrom = a\nmailsubject = b\naddr_list = c\n"
                "smtpserver = d\nsmtpuser = e\nsmtppassword = f\n"
            )
            settings = load_settings(data_dir)

        updated = apply_overrides(
            settings,
            SimpleNamespace(
                no_sendmail=True,
                debug=True,
                keep_attachments=True,
                no_autoreply=True,
                system=True,
                use_api_v2=True,
            ),
        )

        self.assertTrue(settings.send_mail)
        self.assertTrue(updated.debug)
        self.assertFalse(updated.send_mail)
        self.assertFalse(updated.delete_attachments)
        self.assertFalse(updated.session_dbus)
        self.assertTrue(updated.api_v2)
        self.assertEqual(updated.autoreply, "")
