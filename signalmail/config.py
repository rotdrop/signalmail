"""Configuration loading and command-line overrides."""

import configparser
import os
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Tuple


DEFAULT_DATA_DIR = "$HOME/.local/share/signalmail"
DEFAULT_CONFIG_FILE = "$HOME/.config/signalmail/config.ini"


class ConfigurationError(Exception):
    """Raised when signalmail's configuration cannot be loaded."""


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    signal_number: str
    mail_from: str
    mail_subject: str
    recipients: str
    smtp_server: str
    smtp_user: str
    smtp_password: str
    signal_name: str = ""
    debug: bool = False
    send_mail: bool = True
    delete_attachments: bool = True
    session_dbus: bool = True
    api_v2: bool = False
    signal_group_id: str = ""
    signal_cli_path: str = "usr/local/bin/signal-cli/"
    signal_settings_path: str = "$HOME/.local/share/signal-cli/"
    smtp_port: int = 587
    max_attachment_size: float = 5
    body_heading: str = (
        "New Signal message from {senderName} ({senderId}), sent {timestamp}:"
    )
    quote_heading: str = "In reply to {quotedAuthorName} ({quotedAuthorId}):"
    mail_signature: str = ""
    time_format: str = "%Y-%m-%d %H:%M:%S %Z"
    autoreply: str = ""
    autoattach: str = ""
    contacts: Tuple[Tuple[str, str], ...] = ()
    exclude: Tuple[Tuple[str, str], ...] = ()
    headers: Tuple[Tuple[str, str], ...] = ()

    @property
    def attachment_path(self):
        return os.path.join(
            os.path.expandvars(self.signal_settings_path), "attachments", ""
        )


def load_settings(data_dir=DEFAULT_DATA_DIR, config_file=None, signal_account=None):
    """Load configuration separately from the data directory."""
    data_dir = Path(os.path.expandvars(str(data_dir))).expanduser()
    if config_file is None:
        config_path = Path(os.path.expandvars(DEFAULT_CONFIG_FILE)).expanduser()
    else:
        config_path = Path(os.path.expandvars(str(config_file))).expanduser()
        if not config_path.is_absolute():
            config_path = data_dir / config_path

    if not config_path.exists() and config_file is None:
        try:
            config_path.parent.mkdir(parents=True, exist_ok=True)
            config_path.touch()
        except OSError as error:
            raise ConfigurationError(
                "{}\nConfiguration error -- {} must have read/write access".format(
                    error, config_path.parent
                )
            ) from error
        raise ConfigurationError(
            "Configuration error -- {} is empty".format(config_path)
        )

    config = configparser.ConfigParser(allow_no_value=True)
    config.optionxform = str
    config.read(str(config_path))

    try:
        signal_number = signal_account or config["SIGNAL"]["signalnumber"]
        mail_from = config["MAIL"]["mailfrom"]
        mail_subject = config["MAIL"]["mailsubject"]
        recipients = config["MAIL"]["addr_list"]
        smtp_server = config["MAIL"]["smtpserver"]
        smtp_user = config["MAIL"]["smtpuser"]
        smtp_password = config["MAIL"]["smtppassword"]
    except KeyError as error:
        raise ConfigurationError(
            "Configuration error -- {} incomplete".format(config_path)
        ) from error

    switches = (
        config["SWITCHES"]
        if config.has_section("SWITCHES")
        else config["DEFAULT"]
    )
    signal = config["SIGNAL"]
    mail = config["MAIL"]
    signal = config["SIGNAL"]
    other = (
        config["OTHER"] if config.has_section("OTHER") else config["DEFAULT"]
    )
    contacts = (
        config.items("CONTACTS") if config.has_section("CONTACTS") else []
    )
    exclude = config.items("EXCLUDE") if config.has_section("EXCLUDE") else []
    headers = config.items("HEADERS") if config.has_section("HEADERS") else []
    # Support both spellings: signal-cli's config directory key was renamed in
    # the production configuration template.
    signal_settings_path = signal.get(
        "signalsettingspath",
        signal.get(
            "signalconfigpath",
            "$HOME/.local/share/signal-cli/",
        ),
    )

    return Settings(
        data_dir=data_dir,
        signal_number=signal_number,
        mail_from=mail_from,
        mail_subject=mail_subject,
        recipients=recipients,
        smtp_server=smtp_server,
        smtp_user=smtp_user,
        smtp_password=smtp_password,
        signal_name=signal.get("signalname", ""),
        debug=switches.getboolean("debug", fallback=False),
        send_mail=switches.getboolean("sendmail", fallback=True),
        delete_attachments=switches.getboolean(
            "deleteattachments", fallback=True
        ),
        session_dbus=switches.getboolean("sessiondbus", fallback=True),
        api_v2=switches.getboolean("APIV2", fallback=False),
        signal_group_id=signal.get("signalgroupid", ""),
        signal_cli_path=signal.get(
            "signal_cli_path", "usr/local/bin/signal-cli/"
        ),
        signal_settings_path=signal_settings_path,
        smtp_port=int(mail.get("smtpport", fallback="587")),
        max_attachment_size=float(
            mail.get("max_attachmentsize", fallback="5")
        ),
        body_heading=mail.get(
            "bodyheading",
            "New Signal message from {senderName} ({senderId}), "
            "sent {timestamp}:",
        ),
        quote_heading=mail.get(
            "quoteheading",
            "In reply to {quotedAuthorName} ({quotedAuthorId}):",
        ),
        mail_signature=mail.get("mailsignature", ""),
        time_format=other.get(
            "timeformat", "%Y-%m-%d %H:%M:%S %Z"
        ),
        autoreply=other.get("autoreply", ""),
        autoattach=other.get("autoattach", ""),
        contacts=tuple(contacts),
        exclude=tuple(exclude),
        headers=tuple(headers),
    )


def apply_overrides(settings, args):
    """Return settings updated with command-line override flags."""
    updates = {}
    if args.no_sendmail:
        updates["send_mail"] = False
    if args.debug:
        updates["debug"] = True
    if args.keep_attachments:
        updates["delete_attachments"] = False
    if args.no_autoreply:
        updates["autoreply"] = ""
    if args.system:
        updates["session_dbus"] = False
    if args.use_api_v2:
        updates["api_v2"] = True
    return replace(settings, **updates)
