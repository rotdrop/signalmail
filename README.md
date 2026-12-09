# signalmail

**superseded by [rotdrop/signal-message-filter](https://github.com/rotdrop/signal-message-filter)**

signalmail forwards messages from Signal to email. It uses
[signal-cli](https://github.com/AsamK/signal-cli) running in daemon mode and
listens to its JSON-RPC Unix socket. Poll notifications require signal-cli
0.13.23 or newer.

## Security

Messages and attachments pass in the clear over the local Unix socket. Restrict
access to the socket **and its parent directory** to trusted users: anyone with
access can read messages and issue signal-cli commands. signal-cli is an unofficial
client that connects to Signal and encrypts/decrypts messages. Forwarding over
SMTP is inherently insecure unless the mail transport is otherwise protected.

## Installation and configuration

Install signalmail and its Python dependencies (python-magic also needs libmagic):

```sh
python -m pip install .
```

Copy `config_default.ini` to
`$HOME/.config/signalmail/config.ini`, then edit the Signal account, SMTP
server, credentials, and recipient settings. The template is included at
`share/signalmail/config_default.ini` under the Python installation prefix.
The configured `signalconfigpath` (also accepted as `signalsettingspath`) must
point to the signal-cli data directory, which holds Signal attachments.
signalmail needs read access to that directory, and write access to its
`attachments` directory if `deleteattachments` is enabled. Shared contact
avatars are forwarded as attachments as well; do not start signal-cli with
`--ignore-attachments` if these or ordinary attachments are needed.

Configure `[SIGNAL] rpcsocket` to match the socket path used by signal-cli.
Its default is `$XDG_RUNTIME_DIR/signal-cli/socket`; set an explicit path if
`XDG_RUNTIME_DIR` is not defined. For example, add
`--socket=/run/signal-cli/socket` to the daemon's existing options. The daemon
may continue to expose D-Bus at the same time. Ensure the socket and its parent
directory are accessible only to the daemon and signalmail users; account for
socket recreation on daemon restart.

Use the daemon's default `--receive-mode=on-start` (or `on-connection`), not
`manual`. Unix-socket notifications have no replay: messages can be missed while
signalmail is disconnected or stopped. A disconnected socket causes signalmail
to exit with an error; a service manager can restart it but cannot recover
missed notifications.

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
- `--rpc-socket PATH`: override the JSON-RPC Unix socket path.

Existing D-Bus installations must enable the socket and configure `rpcsocket`.
The former `--system`, `--useAPIV2`, `sessiondbus` and `APIV2` options no
longer control signalmail. The independent `contrib/` email-to-Signal gateway
still uses D-Bus.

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

Shared contacts are included as text, with any avatar as an attachment. Poll
creation, votes and closure are forwarded as notifications. Poll options and
votes use zero-based indexes; signalmail does not maintain poll state or vote.

## Known issues

Users may become untrusted after reinstalling Signal, preventing messages from
coming through. See signal-cli's
[trusted keys documentation](https://github.com/AsamK/signal-cli/wiki/Manage-trusted-keys).
You can trust a key with `signal-cli -u yourNumber trust -a untrustedNumber`,
or verify it first with
`signal-cli -u yourNumber trust -v SAFETY_NUMBER -a untrustedNumber`.

## To do

- Add the ability to forward multiple groups to different recipients.
