"""Handle signal-cli JSON-RPC receive notifications."""

import datetime
import os
import sys
from dataclasses import replace

from .attachments import attachment_file
from .email import send_email
from .jsonrpc_client import SignalRpcClient, SignalRpcError, SignalRpcResponseError
from .time_utils import local_timezone, replace_placeholders


def _contact_text(contact):
    lines = ["Shared contact:"]
    name = contact.get("name") or {}
    for key, label in (
        ("prefix", "Prefix"),
        ("given", "Given name"),
        ("middle", "Middle name"),
        ("family", "Family name"),
        ("suffix", "Suffix"),
        ("nickname", "Nickname"),
    ):
        if name.get(key):
            lines.append("{}: {}".format(label, name[key]))
    if contact.get("organization"):
        lines.append("Organization: " + contact["organization"])
    for key, label in (("phone", "Phone"), ("email", "Email")):
        for item in contact.get(key) or []:
            kind = ", ".join(filter(None, (item.get("type"), item.get("label"))))
            lines.append("{}{}: {}".format(
                label, " ({})".format(kind) if kind else "", item.get("value") or ""
            ))
    for address in contact.get("address") or []:
        kind = ", ".join(filter(None, (address.get("type"), address.get("label"))))
        lines.append("Address{}:".format(" ({})".format(kind) if kind else ""))
        for key, label in (
            ("street", "Street"), ("pobox", "PO box"),
            ("neighborhood", "Neighborhood"), ("city", "City"),
            ("region", "Region"), ("postcode", "Postal code"),
            ("country", "Country"),
        ):
            if address.get(key):
                lines.append("  {}: {}".format(label, address[key]))
    if contact.get("avatar"):
        lines.append(
            "Avatar: {} (attached)".format(
                "profile photo" if contact["avatar"].get("isProfile") else "contact photo"
            )
        )
    return "\n".join(lines)


def _poll_text(message):
    sections = []
    poll = message.get("pollCreate")
    if poll:
        lines = ["Poll: " + poll["question"]]
        lines.extend(
            "{}. {}".format(index, option)
            for index, option in enumerate(poll.get("options") or [])
        )
        lines.append("Multiple choices: {}".format("yes" if poll.get("allowMultiple") else "no"))
        sections.append("\n".join(lines))
    vote = message.get("pollVote")
    if vote:
        author = vote.get("authorNumber") or vote.get("authorUuid") or vote.get("author") or "unknown"
        indexes = vote.get("optionIndexes") or []
        sections.append(
            "Poll vote (author: {}, poll timestamp: {}, vote sequence: {}):\n"
            "Selected option indexes (zero-based): {}".format(
                author, vote["targetSentTimestamp"], vote["voteCount"],
                ", ".join(str(index) for index in indexes) if indexes else "none",
            )
        )
    termination = message.get("pollTerminate")
    if termination:
        sections.append("Poll closed (poll timestamp: {})".format(
            termination["targetSentTimestamp"]
        ))
    return sections


def _attachment(raw, settings):
    identifier = raw.get("id")
    if (
        not isinstance(identifier, str)
        or not identifier
        or identifier in (".", "..")
        or "/" in identifier
        or "\\" in identifier
        or "\0" in identifier
    ):
        raise SignalRpcError("Invalid or missing signal-cli attachment ID")
    path = os.path.join(settings.attachment_path, identifier)
    return {
        "file": path,
        "fileName": raw.get("filename") or "",
        "contentType": raw.get("contentType") or "application/octet-stream",
        "size": raw.get("size") if raw.get("size") is not None else os.path.getsize(path),
    }


class SignalMessageHandler:
    def __init__(self, settings, client_factory=SignalRpcClient, email_sender=send_email):
        self.settings = settings
        self.client_factory = client_factory
        self.email_sender = email_sender
        self.signal_client = None
        self.contacts_initialized = False
        self.warned_accounts = set()

    def run(self):
        self.signal_client = self.client_factory(self.settings)
        try:
            for event in self.signal_client.events():
                self.handle_event(event)
        finally:
            self.signal_client.close()

    def _initialize_contacts(self):
        if self.contacts_initialized:
            return
        client = self.signal_client
        for number, name in self.settings.contacts:
            try:
                if name and client.contact_name(number) != name:
                    client.set_contact_name(number, name)
            except SignalRpcResponseError as error:
                print("Cannot set contact name for {}: {}".format(number, error), file=sys.stderr)
        if self.settings.signal_name:
            try:
                if not client.contact_name(self.settings.signal_number):
                    client.set_contact_name(self.settings.signal_number, self.settings.signal_name)
            except SignalRpcResponseError as error:
                print("Cannot set account name: {}".format(error), file=sys.stderr)
        self.contacts_initialized = True

    def _contact_name(self, recipient):
        try:
            return self.signal_client.contact_name(recipient)
        except SignalRpcResponseError as error:
            print("Cannot look up contact {}: {}".format(recipient, error), file=sys.stderr)
            return ""

    def handle_event(self, event):
        settings = self.settings
        account = event.get("account")
        if not account:
            raise SignalRpcError("Receive notification has no account identifier")
        if account != settings.signal_number:
            if account not in self.warned_accounts:
                print(
                    "Ignoring notifications for account {}; configured account is {}".format(
                        account, settings.signal_number
                    ),
                    file=sys.stderr,
                )
                self.warned_accounts.add(account)
            return
        if event.get("exception"):
            print("signal-cli receive error: {}".format(event["exception"]), file=sys.stderr)
        envelope = event.get("envelope") or {}
        data = envelope.get("dataMessage")
        if not data:
            return
        group = data.get("groupInfo") or {}
        if data.get("isEndSession") or group.get("type") == "UPDATE":
            return
        sender = envelope.get("sourceNumber") or envelope.get("sourceUuid") or envelope.get("source") or ""
        if any(number == sender for number, _ in settings.exclude):
            return
        self._initialize_contacts()
        client = self.signal_client
        sender_name = next(
            (name for number, name in settings.contacts if number == sender and name),
            envelope.get("sourceName") or "unknown",
        )
        group_id = group.get("groupId") or ""
        group_name = group.get("groupName") or ""
        message = data.get("message") or ""
        mentions = data.get("mentions") or []
        if mentions:
            encoded = message.encode("utf-16-le")
            parts = []
            offset = 0
            for mention in mentions:
                start = mention["start"] * 2
                end = start + mention["length"] * 2
                recipient = mention.get("number") or mention.get("uuid") or mention.get("name") or ""
                name = self._contact_name(recipient)
                parts.append(encoded[offset:start].decode("utf-16-le"))
                parts.append("@" + recipient + (" ({})".format(name) if name else ""))
                offset = end
            parts.append(encoded[offset:].decode("utf-16-le"))
            message = "".join(parts)

        attachments = [_attachment(item, settings) for item in data.get("attachments") or []]
        sections = [message] if message else []
        for contact in data.get("contacts") or []:
            sections.append(_contact_text(contact))
            avatar = (contact.get("avatar") or {}).get("attachment")
            if avatar:
                attachments.append(_attachment(avatar, settings))
        sections.extend(_poll_text(data))
        message = "\n\n".join(sections)

        if settings.autoreply and sender and not (data.get("pollVote") or data.get("pollTerminate")):
            try:
                client.send_message(sender, settings.autoreply, settings.autoattach)
            except SignalRpcResponseError as error:
                print("Cannot send autoreply: {}".format(error), file=sys.stderr)

        raw_timestamp = data.get("timestamp") or envelope["timestamp"]
        timestamp = datetime.datetime.fromtimestamp(raw_timestamp / 1000, local_timezone())
        quote = data.get("quote") or {}
        quoted_author = quote.get("authorNumber") or quote.get("authorUuid") or quote.get("author") or ""
        quoted_name = (self._contact_name(quoted_author) or "unknown") if quoted_author else ""
        replacements = {
            "{senderId}": sender,
            "{senderName}": sender_name,
            "{groupId}": group_id,
            "{groupName}": group_name,
            "{timestamp}": timestamp.strftime(settings.time_format),
            "{timestampRaw}": str(raw_timestamp),
            "{quotedAuthorId}": quoted_author,
            "{quotedAuthorName}": quoted_name,
            "{quotedMessageId}": str(quote.get("id") or ""),
        }
        rendered_quote = ""
        if quote.get("text"):
            rendered_quote = (
                replace_placeholders(settings.quote_heading, replacements).strip()
                + "\n> " + quote["text"] + "\n\n"
            )
        mail_text = (
            replace_placeholders(settings.body_heading, replacements).strip()
            + "\n\n" + rendered_quote + message
        )
        if settings.mail_signature:
            mail_text += "\n\n-- \n" + replace_placeholders(settings.mail_signature, replacements)
        if settings.debug:
            print("## Message :\n{}\n## end of message".format(mail_text))
        if settings.send_mail:
            headers = {
                name: replace_placeholders(value, replacements)
                for name, value in settings.headers if value
            }
            self.email_sender(
                replace(
                    settings,
                    mail_from=replace_placeholders(settings.mail_from, replacements),
                    mail_subject=replace_placeholders(settings.mail_subject, replacements),
                ),
                mail_text, attachments, headers=headers,
            )
        if attachments and settings.delete_attachments:
            for path in {attachment_file(item, settings.attachment_path) for item in attachments}:
                os.remove(path)
