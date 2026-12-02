import io
import smtplib
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email import policy
from email.parser import Parser
from unittest.mock import patch

from signalmail.cli import main
from signalmail.config import Settings


class TestEmailTests(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(
            signal_number="+123",
            signal_name="Test gateway",
            mail_from='"{senderName}" <sender@example.com>',
            mail_subject="Forwarded message from {senderName}",
            recipients="one@example.com,two@example.com",
            smtp_server="smtp.example.com",
            smtp_user="user",
            smtp_password="password",
            send_mail=False,
        )

    def test_sends_configured_test_email_without_signal(self):
        with patch("signalmail.cli.load_settings", return_value=self.settings):
            with patch("signalmail.email.smtplib.SMTP") as smtp:
                with patch("signalmail.cli.SignalMessageHandler") as handler:
                    with redirect_stdout(io.StringIO()) as output:
                        result = main(["--test-email"])

        self.assertEqual(result, 0)
        handler.assert_not_called()
        smtp.assert_called_once_with("smtp.example.com", 587, timeout=10)
        client = smtp.return_value
        client.starttls.assert_called_once()
        client.login.assert_called_once_with("user", "password")
        sender, recipients, raw_message = client.sendmail.call_args.args
        self.assertEqual(sender, '"Test gateway" <sender@example.com>')
        self.assertEqual(recipients, ["one@example.com", "two@example.com"])
        message = Parser(policy=policy.default).parsestr(raw_message)
        self.assertEqual(message["Subject"], "signalmail test email")
        self.assertIn("verify the configured SMTP service", message.get_content())
        self.assertEqual(list(message.iter_attachments()), [])
        self.assertIn("Test email sent", output.getvalue())

    def test_reports_connection_and_authentication_failures(self):
        for error in (
            OSError("connection refused"),
            smtplib.SMTPAuthenticationError(535, b"authentication failed"),
        ):
            with self.subTest(error=error):
                with patch("signalmail.cli.load_settings", return_value=self.settings):
                    with patch("signalmail.email.smtplib.SMTP") as smtp:
                        if isinstance(error, smtplib.SMTPAuthenticationError):
                            smtp.return_value.login.side_effect = error
                        else:
                            smtp.side_effect = error
                        with redirect_stderr(io.StringIO()) as errors:
                            with redirect_stdout(io.StringIO()) as output:
                                result = main(["--test-email"])
                self.assertEqual(result, 1)
                self.assertIn("Test email failed", errors.getvalue())
                self.assertNotIn("Test email sent", output.getvalue())

    def test_rejects_no_sendmail_before_loading_config(self):
        with patch("signalmail.cli.load_settings") as loader:
            with redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as error:
                    main(["--test-email", "--no-sendmail"])
        self.assertEqual(error.exception.code, 2)
        loader.assert_not_called()
