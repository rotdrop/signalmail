"""Connection helpers for signal-cli's DBus service."""

import sys


def connect_to_dbus(settings):
    if settings.session_dbus:
        from pydbus import SessionBus

        bus = SessionBus()
        try:
            signal_client = bus.get(
                "org.asamk.Signal", "_" + settings.signal_number[1:]
            )
            if settings.debug:
                print(
                    "Using session DBus for /org/asamk/Signal/_"
                    + settings.signal_number[1:]
                )
        except Exception:
            if settings.debug:
                print(
                    "Could not connect to DBus using /org/asamk/Signal/_"
                    + settings.signal_number[1:]
                    + ", trying alternative"
                )
            try:
                signal_client = bus.get("org.asamk.Signal")
                if settings.signal_number != signal_client.getSelfNumber():
                    raise RuntimeError("signal-cli account does not match config")
                if settings.debug:
                    print("Using session DBus on /org/asamk/Signal")
            except Exception:
                if settings.debug:
                    print("Could not connect to DBus using /org/asamk/Signal")
                print(
                    "Daemon error -- did you remember to specify --username "
                    "to signal-cli and start it in daemon mode?",
                    file=sys.stderr,
                )
                raise SystemExit(1)
    else:
        from pydbus import SystemBus

        try:
            bus = SystemBus()
            signal_client = bus.get(
                "org.asamk.Signal", "_" + settings.signal_number[1:]
            )
            if settings.debug:
                print(
                    "Using system DBus for /org/asamk/Signal/_"
                    + settings.signal_number[1:]
                )
        except Exception:
            if settings.debug:
                print("Could not connect to system DBus")
            print(
                "Daemon error -- did you remember to specify --system to "
                "signal-cli and start it in daemon mode?",
                file=sys.stderr,
            )
            raise SystemExit(1)
    return signal_client


def create_main_loop():
    from gi.repository import GLib

    return GLib.MainLoop()
