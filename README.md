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

On recent Debian/Ubuntu systems, install PyGObject's build dependencies:

```sh
sudo apt-get update
sudo apt-get install gcc pkg-config python3-dev libgirepository-2.0-dev libcairo2-dev
```

Older releases may need a compatible PyGObject version and different package
names; see the [PyGObject installation guide](https://pygobject.gnome.org/getting_started.html).
Then install signalmail and its Python dependencies:

```sh
python -m pip install .
```

Copy `config_default.ini` to
`$HOME/.config/signalmail/config.ini`, then edit the Signal account, SMTP
server, credentials, and recipient settings. The template is included at
`share/signalmail/config_default.ini` under the Python installation prefix.
The configured `signalconfigpath` (also accepted as `signalsettingspath`) must
point to the signal-cli data directory, which holds Signal attachments.

Existing installations should move their configuration from
`$HOME/.local/share/signalmail/config.ini` to
`$HOME/.config/signalmail/config.ini`. Alternatively, pass
`--config-file "$HOME/.local/share/signalmail/config.ini"` to keep using the
old location. The former `--data-dir` option is no longer available.

Run the installed command with `signalmail`. From a source checkout, use
`python signalmail.py`.

## Command-line options

- `--config-file PATH`: use a different configuration file (absolute or relative to the working directory).
- `--signal-account NUMBER`: override the configured Signal account.
- `--no-sendmail`: do not send email, regardless of configuration.
- `--test-email`: send a test email to the configured recipients and exit without
  connecting to Signal. This sends even if `sendmail = False` in the configuration;
  it cannot be combined with `--no-sendmail`.
- `--keep-attachments`: keep processed attachments.
- `--debug`: enable debug output.
- `--no-autoreply`: disable the configured automatic reply.
- `--system`: use system DBus instead of session DBus.
- `--useAPIV2`: use the signal-cli API V2 callbacks.

Automatic reply text and its optional attachment are configured with
`autoreply` and `autoattach` in the `[OTHER]` section.

To check SMTP connectivity, TLS, authentication, and delivery submission, run
`signalmail --test-email` (optionally with `--config-file PATH`). SMTP failures
are reported with a nonzero exit status; successful submission does not guarantee
delivery to the recipient's inbox.

The `[MAIL]` section supports placeholders such as `{senderName}`,
`{senderId}`, `{groupName}`, `{groupId}`, `{timestamp}`, and quote metadata.
Optional `[HEADERS]` values use the same placeholders. `[EXCLUDE]` lists
Signal senders that should not be forwarded. The `contrib/` directory contains
examples for a systemd service and a Dovecot Sieve email-to-Signal gateway.

## Development

Run the tests with:

```sh
python -m unittest discover -s tests
```

## Known issues

- Shared contacts are not forwarded: signal-cli's DBus message events do not
  include the shared-contact data. Ask the sender to send the contact details
  as text or as a vCard attachment instead.

Users may become untrusted after reinstalling Signal, preventing messages from
coming through. See signal-cli's
[trusted keys documentation](https://github.com/AsamK/signal-cli/wiki/Manage-trusted-keys).
You can trust a key with `signal-cli -u yourNumber trust -a untrustedNumber`,
or verify it first with
`signal-cli -u yourNumber trust -v SAFETY_NUMBER -a untrustedNumber`.

## To do

- Add the ability to forward multiple groups to different recipients.
