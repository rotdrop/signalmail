"""Command-line entry point."""

import argparse
import sys

from . import __version__
from .config import (
    DEFAULT_CONFIG_FILE,
    DEFAULT_DATA_DIR,
    ConfigurationError,
    apply_overrides,
    load_settings,
)
from .dbus_client import create_main_loop
from .handlers import SignalMessageHandler


def create_parser():
    parser = argparse.ArgumentParser(
        description=(
            "signalmail forwards Signal messages to email using signal-cli."
        )
    )
    parser.add_argument(
        "--no-sendmail",
        dest="no_sendmail",
        action="store_true",
        help="override config and do not send mail",
    )
    parser.add_argument(
        "--keep-attachments",
        dest="keep_attachments",
        action="store_true",
        help="override config and keep attachments",
    )
    parser.add_argument(
        "--data-dir",
        default=DEFAULT_DATA_DIR,
        help="set data directory (default: {})".format(DEFAULT_DATA_DIR),
    )
    parser.add_argument(
        "--config-file",
        help=(
            "set config file (absolute or relative to --data-dir; "
            "default: {})".format(DEFAULT_CONFIG_FILE)
        ),
    )
    parser.add_argument(
        "--signal-account",
        dest="signal_account",
        help="override config and use this Signal account",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="override config and switch on debug mode",
    )
    parser.add_argument(
        "--no-autoreply",
        dest="no_autoreply",
        action="store_true",
        help="override config and do not send autoreply",
    )
    parser.add_argument(
        "--system",
        action="store_true",
        help="override config and use system DBus",
    )
    parser.add_argument(
        "--useAPIV2",
        dest="use_api_v2",
        action="store_true",
        help="override config and use API V2",
    )
    return parser


def main(argv=None):
    args = create_parser().parse_args(argv)
    try:
        settings = apply_overrides(
            load_settings(
                args.data_dir,
                config_file=args.config_file,
                signal_account=args.signal_account,
            ),
            args,
        )
    except ConfigurationError as error:
        print(error, file=sys.stderr)
        return 1

    if settings.debug:
        print("signalmail v{}, starting".format(__version__))
    handler = SignalMessageHandler(
        settings, loop_factory=create_main_loop
    )
    handler.run()
    return 0
