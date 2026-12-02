# signalmail

signalmail forwards messages from Signal to email. It uses
[signal-cli](https://github.com/AsamK/signal-cli) running in daemon mode and
listens to its DBus service.

## Security

Messages and attachments pass in the clear over the local DBus connection, so
signalmail relies on DBus security to protect them. signal-cli is an unofficial
client that connects to Signal and encrypts/decrypts messages. Forwarding over
SMTP is inherently insecure unless the mail transport is otherwise protected.

## Installation and configuration

Install the system DBus/GObject development libraries required by PyGObject,
then install signalmail and its Python dependencies:

```sh
python -m pip install .
```

Copy `config_default.ini` to
`$HOME/.local/share/signalmail/config.ini`, then edit the Signal account, SMTP
server, credentials, and recipient settings. The template is included at
`share/signalmail/config_default.ini` under the Python installation prefix.
The configured
`signalsettingspath` must point to the signal-cli data directory.

Run the installed command with `signalmail`. From a source checkout, use
`python signalmail.py`.

## Command-line options

- `--data-dir PATH`: use a different configuration directory.
- `--no-sendmail`: do not send email, regardless of configuration.
- `--keep-attachments`: keep processed attachments.
- `--debug`: enable debug output.
- `--no-autoreply`: disable the configured automatic reply.
- `--system`: use system DBus instead of session DBus.
- `--useAPIV2`: use the signal-cli API V2 callbacks.

Automatic reply text and its optional attachment are configured with
`autoreply` and `autoattach` in the `[OTHER]` section.

## Development

Run the tests with:

```sh
python -m unittest discover -s tests
```

## Known issues

Users may become untrusted after reinstalling Signal, preventing messages from
coming through. See signal-cli's
[trusted keys documentation](https://github.com/AsamK/signal-cli/wiki/Manage-trusted-keys).
You can trust a key with `signal-cli -u yourNumber trust -a untrustedNumber`,
or verify it first with
`signal-cli -u yourNumber trust -v SAFETY_NUMBER -a untrustedNumber`.

## To do

- Add the ability to forward multiple groups to different recipients.
