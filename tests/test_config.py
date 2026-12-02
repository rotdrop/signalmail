import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from signalmail.cli import create_parser
from signalmail.config import (
    ConfigurationError,
    apply_overrides,
    load_settings,
)


class LoadSettingsTests(unittest.TestCase):
    def test_default_cli_loads_config_from_home_config_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            home = Path(temporary_directory)
            config_dir = home / ".config" / "signalmail"
            config_dir.mkdir(parents=True)
            (config_dir / "config.ini").write_text(
                "[SIGNAL]\nsignalnumber = +123\n"
                "[MAIL]\nmailfrom = a\nmailsubject = b\naddr_list = c\n"
                "smtpserver = d\nsmtpuser = e\nsmtppassword = f\n"
            )
            with patch.dict(os.environ, {"HOME": str(home)}):
                args = create_parser().parse_args([])
                settings = load_settings(args.data_dir)

            self.assertEqual(settings.data_dir, home / ".local" / "share" / "signalmail")
            self.assertEqual(settings.signal_number, "+123")
            self.assertFalse((home / ".local" / "share" / "signalmail").exists())

    def test_explicit_data_dir_does_not_change_default_config_location(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            home = Path(temporary_directory)
            config_dir = home / ".config" / "signalmail"
            config_dir.mkdir(parents=True)
            (config_dir / "config.ini").write_text(
                "[SIGNAL]\nsignalnumber = +123\n"
                "[MAIL]\nmailfrom = a\nmailsubject = b\naddr_list = c\n"
                "smtpserver = d\nsmtpuser = e\nsmtppassword = f\n"
            )
            data_dir = home / "custom-data"
            with patch.dict(os.environ, {"HOME": str(home)}):
                args = create_parser().parse_args(["--data-dir", str(data_dir)])
                settings = load_settings(args.data_dir, args.config_file)
            self.assertEqual(settings.data_dir, data_dir)
            self.assertEqual(settings.signal_number, "+123")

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

            settings = load_settings(data_dir, config_file="config.ini")

        self.assertEqual(settings.signal_number, "+123")
        self.assertEqual(settings.smtp_port, 2525)
        self.assertEqual(settings.max_attachment_size, 3.5)
        self.assertTrue(settings.debug)
        self.assertFalse(settings.send_mail)
        self.assertEqual(settings.contacts, (("+123", "Known sender"),))
        self.assertEqual(settings.attachment_path, "/tmp/signal/attachments/")

    def test_missing_default_config_is_created_in_config_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            home = Path(temporary_directory)
            old_dir = home / ".local" / "share" / "signalmail"
            old_dir.mkdir(parents=True)
            (old_dir / "config.ini").write_text("legacy")
            with patch.dict(os.environ, {"HOME": str(home)}):
                with self.assertRaisesRegex(ConfigurationError, "is empty"):
                    load_settings()
            self.assertTrue((home / ".config" / "signalmail" / "config.ini").is_file())
            self.assertEqual((old_dir / "config.ini").read_text(), "legacy")

    def test_missing_explicit_config_does_not_create_default_file(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            home = Path(temporary_directory)
            with patch.dict(os.environ, {"HOME": str(home)}):
                with self.assertRaisesRegex(ConfigurationError, "incomplete"):
                    load_settings(home, config_file="missing.ini")
            self.assertFalse((home / "missing.ini").exists())
            self.assertFalse((home / ".config" / "signalmail" / "config.ini").exists())

    def test_required_configuration_is_reported(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            (Path(temporary_directory) / "config.ini").write_text("[SIGNAL]\n")

            with self.assertRaisesRegex(ConfigurationError, "incomplete"):
                load_settings(temporary_directory, config_file="config.ini")

    def test_reads_production_templates_and_exclusions(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            (data_dir / "custom.ini").write_text(
                "[SIGNAL]\nsignalnumber = +123\nsignalconfigpath = /var/lib/signal\n"
                "[MAIL]\nmailfrom = {senderName} <sender@example.com>\n"
                "mailsubject = {groupName}\naddr_list = receiver@example.com\n"
                "smtpserver = smtp.example.com\nsmtpuser = user\n"
                "smtppassword = password\n"
                "bodyheading = {senderId} at {timestamp}\n"
                "quoteheading = Reply to {quotedAuthorName}\n"
                "mailsignature = {senderName}\n"
                "[OTHER]\ntimeformat = %%Y\n"
                "[HEADERS]\nX-Signal-Sender = {senderId}\n"
                "[EXCLUDE]\n+456 = ignored\n"
            )

            settings = load_settings(data_dir, config_file="custom.ini")

        self.assertEqual(settings.signal_settings_path, "/var/lib/signal")
        self.assertEqual(settings.body_heading, "{senderId} at {timestamp}")
        self.assertEqual(settings.time_format, "%Y")
        self.assertEqual(settings.headers, (("X-Signal-Sender", "{senderId}"),))
        self.assertEqual(settings.exclude, (("+456", "ignored"),))

    def test_default_template_loads_including_bare_exclusion(self):
        repository_root = Path(__file__).parent.parent
        settings = load_settings(
            repository_root,
            config_file=repository_root / "config_default.ini",
        )

        self.assertIn(("+1234567", ""), settings.exclude)
        self.assertEqual(settings.signal_name, "Signal Email Gateway")

    def test_config_file_can_be_absolute_and_account_can_be_overridden(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            config_path = Path(temporary_directory) / "separate.ini"
            config_path.write_text(
                "[SIGNAL]\nsignalnumber = +123\n"
                "[MAIL]\nmailfrom = a\nmailsubject = b\naddr_list = c\n"
                "smtpserver = d\nsmtpuser = e\nsmtppassword = f\n"
            )

            settings = load_settings(
                temporary_directory,
                config_file=config_path,
                signal_account="+789",
            )

        self.assertEqual(settings.signal_number, "+789")

    def test_command_line_overrides_do_not_mutate_settings(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            data_dir = Path(temporary_directory)
            (data_dir / "config.ini").write_text(
                "[SIGNAL]\nsignalnumber = +123\n"
                "[MAIL]\nmailfrom = a\nmailsubject = b\naddr_list = c\n"
                "smtpserver = d\nsmtpuser = e\nsmtppassword = f\n"
            )
            settings = load_settings(data_dir, config_file="config.ini")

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
