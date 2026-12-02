"""Email composition and SMTP delivery."""

import mimetypes
import os
import smtplib
from email.message import EmailMessage

from .attachments import (
    attachment_content_type,
    attachment_file,
    attachment_file_size,
    attachment_remote_name,
)


def send_email(settings, message, attachment_list, headers=None, smtp_factory=None):
    """Build and send one message using the configured SMTP server."""
    email_message = EmailMessage()
    email_message["From"] = settings.mail_from
    email_message["To"] = settings.recipients
    email_message["Subject"] = settings.mail_subject
    for header, value in (headers or {}).items():
        email_message[header] = value
    email_message.set_content(message)

    for raw_attachment in attachment_list:
        attachment = attachment_file(raw_attachment, settings.attachment_path)
        size_mb = (
            attachment_file_size(raw_attachment, settings.attachment_path)
            / 1024.0
            / 1024.0
        )
        if settings.debug:
            print("DEBUG - send_email(): attachmentsize=", size_mb, "MB")
        if size_mb <= settings.max_attachment_size:
            content_type, raw_data = attachment_content_type(
                raw_attachment, settings.attachment_path
            )
            if settings.debug:
                print("DEBUG - send_email(): ctype=", content_type)
            main_type, sub_type = content_type.split("/", 1)
            extension = mimetypes.guess_extension(content_type, strict=False) or ""
            filename = attachment_remote_name(raw_attachment)
            if not filename:
                filename = os.path.basename(attachment) + extension
            email_message.add_attachment(
                raw_data,
                maintype=main_type,
                subtype=sub_type,
                filename=filename,
            )
        elif settings.debug:
            print(
                "DEBUG - send_email(): Attachment size of {} bigger than "
                "maximum size of {} MB, skipping!".format(
                    size_mb, settings.max_attachment_size
                )
            )

    smtp_factory = smtp_factory or smtplib.SMTP
    server = smtp_factory(settings.smtp_server, settings.smtp_port, timeout=10)
    if settings.debug:
        server.set_debuglevel(1)
    server.starttls()
    server.login(settings.smtp_user, settings.smtp_password)
    server.sendmail(
        settings.mail_from,
        settings.recipients.split(","),
        email_message.as_string(),
    )
    server.quit()
