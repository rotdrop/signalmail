"""Signal DBus event handlers."""

import base64
import datetime
import os
import sys
from dataclasses import replace

from . import __version__
from .attachments import attachment_file
from .dbus_client import connect_to_dbus, create_main_loop
from .email import send_email
from .time_utils import local_timezone, replace_placeholders


class SignalMessageHandler:
    def __init__(
        self,
        settings,
        dbus_connector=connect_to_dbus,
        email_sender=send_email,
        loop_factory=create_main_loop,
    ):
        self.settings = settings
        self.dbus_connector = dbus_connector
        self.email_sender = email_sender
        self.loop_factory = loop_factory
        self.api_v2 = settings.api_v2
        self.signal_client = None

    def _client(self):
        if self.signal_client is None:
            self.signal_client = self.dbus_connector(self.settings)
        return self.signal_client

    def run(self):
        settings = self.settings
        if settings.debug:
            print("DEBUG - main(): called")
            print(
                "signalmail v{}, Timestamp: ".format(__version__)
                + str(datetime.datetime.now())
            )
            print(
                "Switch settings: debug = "
                + str(settings.debug)
                + ", sendmail = "
                + str(settings.send_mail)
                + ", deleteattachments = "
                + str(settings.delete_attachments)
                + ", sessiondbus = "
                + str(settings.session_dbus)
                + ", APIV2 = "
                + str(settings.api_v2)
            )
            if settings.autoreply:
                print("autoreply=" + settings.autoreply)
            if settings.autoattach:
                print("autoattach = " + settings.autoattach)

        loop = self.loop_factory()
        signal_client = self.dbus_connector(settings)
        self.signal_client = signal_client
        for contact_number, contact_name in settings.contacts:
            try:
                if signal_client.getContactName(contact_number) != contact_name:
                    signal_client.setContactName(contact_number, contact_name)
            except Exception:
                if settings.debug:
                    print(
                        "DEBUG - unable to set contact name for "
                        + contact_number
                    )
        if settings.signal_name:
            try:
                if not signal_client.getContactName(settings.signal_number):
                    signal_client.setContactName(
                        settings.signal_number, settings.signal_name
                    )
            except Exception:
                if settings.debug:
                    print(
                        "DEBUG - unable to set configured Signal account name"
                    )

        signal_client.onMessageReceivedV2 = self.msg_rcv_v2
        signal_client.onMessageReceived = self.msg_rcv
        signal_client.onReceiptReceived = self.receipt_rcv
        signal_client.onReceiptReceivedV2 = self.receipt_rcv_v2
        signal_client.onSyncMessageReceived = self.sync_rcv
        signal_client.onSyncMessageReceivedV2 = self.sync_rcv_v2
        loop.run()

        if settings.debug:
            print("DEBUG - main(): finished")

    def msg_rcv(self, timestamp, sender, group_id, message, attachment_list):
        if self.api_v2:
            return
        if self.settings.debug:
            print("msgRcv called")
            print(
                "timestamp: ",
                timestamp,
                " sender: ",
                sender,
                " groupId: ",
                group_id,
                " message: ",
                message,
                " attachmentList: ",
                attachment_list,
            )
        self.msg_rcv_v2(
            timestamp,
            sender,
            group_id,
            message,
            {"attachments": attachment_list},
        )

    def msg_rcv_v2(self, timestamp, sender, group_id, message, extras):
        settings = self.settings
        self.api_v2 = True
        extras = extras or {}
        if not isinstance(extras, dict):
            extras = {"attachments": extras}
        if any(number == sender for number, _ in settings.exclude):
            if settings.debug:
                print("DEBUG - excluding " + sender)
            return

        mention_list = extras.get("mentions", [])
        attachment_list = extras.get("attachments", [])
        if settings.debug:
            print("msgRcvV2 called")
            print(
                "timestamp: ",
                timestamp,
                " sender: ",
                sender,
                " groupId: ",
                group_id,
                " message: ",
                message,
                " attachmentList: ",
                attachment_list,
            )
            print("mentionList: ", mention_list)
            print("extras: ", extras)

        signal_client = self._client()
        if group_id:
            group_bytes = (
                group_id if isinstance(group_id, bytes) else str(group_id).encode()
            )
            group_id_encoded = base64.b64encode(group_bytes).decode("utf-8")
            group_name = signal_client.getGroupName(group_id)
        else:
            group_id_encoded = ""
            group_name = ""

        if settings.autoreply and sender:
            if settings.debug:
                print(
                    "DEBUG - msgRcvV2(): sending autoreply '"
                    + settings.autoreply
                    + "' and attachment '"
                    + settings.autoattach
                    + "' to sender '"
                    + sender
                    + "'"
                )
            try:
                signal_client.sendMessage(
                    settings.autoreply, [settings.autoattach], sender
                )
            except Exception as error:
                print("Unexpected error:", sys.exc_info()[0])
                print("Cannot send autoreply", file=sys.stderr)
                print(error, " ", type(error), file=sys.stderr)
                print("signal-desktop might be running")

        sender_name = "unknown"
        try:
            sender_name = signal_client.getContactName(sender) or sender_name
        except Exception:
            pass
        for number, name in settings.contacts:
            if number == sender and name:
                sender_name = name
                break

        if mention_list:
            last_index = 0
            new_message = ""
            for mention in mention_list:
                if isinstance(mention, dict):
                    number = mention["recipient"]
                    position = mention["start"]
                    length = mention["length"]
                else:
                    number, position, length = mention[0], mention[1], mention[2]
                message_part = message[last_index:position]
                try:
                    name = signal_client.getContactName(number)
                except Exception:
                    name = ""
                new_message += message_part + "@" + number
                if name:
                    new_message += " (" + name + ")"
                last_index = position + length
                if settings.debug:
                    print("DEBUG - msgRcvV2() building message:", new_message)
            if last_index <= len(message):
                new_message += message[last_index:]
            message = new_message
            if settings.debug:
                print("DEBUG - msgRcvV2() final message is:", message)

        raw_timestamp = timestamp
        timestamp = datetime.datetime.fromtimestamp(
            float(str(timestamp)[:-3]), local_timezone()
        )

        quoted_author_id = ""
        quoted_author_name = ""
        quoted_message_id = ""
        quoted_text = ""
        quote = extras.get("quote", {})
        if quote:
            quoted_text = quote.get("text", "")
            quoted_author_id = quote.get("author", "")
            quoted_message_id = quote.get("id", "")
            try:
                quoted_author_name = (
                    signal_client.getContactName(quoted_author_id) or "unknown"
                )
            except Exception:
                quoted_author_name = "unknown"

        replacements = {
            "{senderId}": sender,
            "{senderName}": sender_name,
            "{groupId}": group_id_encoded,
            "{groupName}": group_name,
            "{timestamp}": timestamp.strftime(settings.time_format),
            "{timestampRaw}": str(raw_timestamp),
            "{quotedAuthorId}": quoted_author_id,
            "{quotedAuthorName}": quoted_author_name,
            "{quotedMessageId}": str(quoted_message_id),
        }
        rendered_quote = ""
        if quoted_text:
            rendered_quote = (
                replace_placeholders(settings.quote_heading, replacements).strip()
                + "\n> "
                + quoted_text
                + "\n\n"
            )
        mail_text = (
            replace_placeholders(settings.body_heading, replacements).strip()
            + "\n\n"
            + rendered_quote
            + message
        )
        if settings.mail_signature:
            mail_text += (
                "\n\n-- \n"
                + replace_placeholders(settings.mail_signature, replacements)
            )
        if settings.debug:
            print("## Message :")
            print(mail_text)
            print("## end of message")

        if settings.send_mail:
            if settings.debug:
                print("\nsignalmail is sending emails")
            headers = {
                name: replace_placeholders(value, replacements)
                for name, value in settings.headers
                if value
            }
            self.email_sender(
                replace(
                    settings,
                    mail_from=replace_placeholders(settings.mail_from, replacements),
                    mail_subject=replace_placeholders(
                        settings.mail_subject, replacements
                    ),
                ),
                mail_text,
                attachment_list,
                headers=headers,
            )
        elif settings.debug:
            print("\nsignalmail is not sending emails")

        if attachment_list and settings.delete_attachments:
            if settings.debug:
                print("DEBUG - main(): removing attachments")
            for raw_attachment in attachment_list:
                attachment = attachment_file(
                    raw_attachment, settings.attachment_path
                )
                if settings.debug:
                    print("DEBUG - main(): removing attachment " + attachment)
                os.remove(attachment)

    def receipt_rcv(self, timestamp, sender):
        if self.api_v2:
            return
        if self.settings.debug:
            print("rcptRcv called")
            print(sender)

    def receipt_rcv_v2(self, timestamp, sender, event_type, extras):
        self.api_v2 = True
        if self.settings.debug:
            print(
                "rcptRcvV2 called",
                "timestamp: ",
                timestamp,
                ", sender: ",
                sender,
                ", type: ",
                event_type,
                ", extras: ",
                extras,
            )

    def sync_rcv(
        self, timestamp, sender, destination, group_id, message, attachment_list
    ):
        if self.api_v2:
            return
        if self.settings.debug:
            print("syncRcv called")
            print(sender)

    def sync_rcv_v2(
        self, timestamp, sender, destination, group_id, message, extras
    ):
        self.api_v2 = True
        if self.settings.debug:
            print("syncRcvV2 called")
            print(sender)
