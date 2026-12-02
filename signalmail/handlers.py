"""Signal DBus event handlers."""

import datetime
import os
import sys

from .attachments import attachment_file
from .dbus_client import connect_to_dbus, create_main_loop
from .email import send_email
from . import __version__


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
            )
            if settings.autoreply:
                print("autoreply=" + settings.autoreply)
            if settings.autoattach:
                print("autoattach = " + settings.autoattach)
            print("data_dir=", settings.data_dir)
            print("startup: APIV2 is", self.api_v2)

        loop = self.loop_factory()
        signal_client = self.dbus_connector(settings)
        signal_client.onMessageReceivedV2 = self.msg_rcv_v2
        signal_client.onMessageReceived = self.msg_rcv
        signal_client.onReceiptReceived = self.receipt_rcv
        signal_client.onReceiptReceivedV2 = self.receipt_rcv_v2
        signal_client.onSyncMessageReceived = self.sync_rcv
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
            timestamp, sender, group_id, message, [], attachment_list
        )

    def msg_rcv_v2(
        self, timestamp, sender, group_id, message, mention_list, attachment_list
    ):
        settings = self.settings
        self.api_v2 = True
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

        if settings.autoreply and sender:
            signal_client = self.dbus_connector(settings)
            if settings.debug:
                print(
                    "DEBUG - msgRcvV2(): sending autoreply "
                    + settings.autoreply
                    + " and attachment "
                    + settings.autoattach
                    + " to sender "
                    + sender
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
        if settings.contacts:
            if settings.debug:
                print("DEBUG - msgRcvV2() - checking contacts")
            for number, name in settings.contacts:
                if number == sender:
                    sender_name = name
            if settings.debug:
                print("DEBUG - msgRcvV2() - Message - sender name: " + sender_name)
        elif settings.debug:
            print("DEBUG - msgRcvV2() - no contacts!")

        if mention_list:
            last_index = 0
            new_message = ""
            signal_client = self.dbus_connector(settings)
            for mention in mention_list:
                number, position, length = mention[0], mention[1], mention[2]
                message_part = message[last_index:position]
                name = signal_client.getContactName(number)
                new_message += message_part + "@" + name
                last_index = position + length
                if settings.debug:
                    print("DEBUG - msgRcvV2() building message:", new_message)
            if last_index <= len(message):
                new_message += message[last_index:]
            message = new_message
            if settings.debug:
                print("DEBUG - msgRcvV2() final message is:", message)

        timestamp = datetime.datetime.fromtimestamp(
            float(str(timestamp)[:-3]), datetime.timezone.utc
        ).replace(tzinfo=None)
        mail_text = (
            "New Signal message from "
            + str(sender_name)
            + " ("
            + str(sender)
            + "), sent "
            + str(timestamp)
            + " ...\n"
            + message
            + "\n\n"
        )
        if settings.debug:
            print("## Message :")
            print(mail_text)
            print("## end of message")

        if settings.send_mail:
            if settings.debug:
                print("\nsignalmail is sending emails")
            self.email_sender(settings, mail_text, attachment_list)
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

    def receipt_rcv_v2(
        self, timestamp, sender, is_delivery, is_read, is_viewed
    ):
        self.api_v2 = True
        if self.settings.debug:
            print("rcptRcvV2 called")
            print(
                "timestamp: ",
                timestamp,
                " sender: ",
                sender,
                " isDelivery: ",
                is_delivery,
                " isRead: ",
                is_read,
                " isViewed: ",
                is_viewed,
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
        self,
        timestamp,
        sender,
        destination,
        group_id,
        message,
        mention_list,
        attachment_list,
    ):
        self.api_v2 = True
        if self.settings.debug:
            print("syncRcvV2 called")
            print(sender)
