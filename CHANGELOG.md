# Changelog

## [Unreleased]
- replaced signalmail's D-Bus connection with a JSON-RPC Unix socket; forward
  shared contacts and poll notifications (existing D-Bus deployments must
  configure a socket)
- fixed forwarding attachments whose metadata omits the original filename
- fixed placeholder rendering in forwarded email subjects and From addresses
- added `--test-email` to test SMTP delivery without connecting to Signal
- moved the default configuration file to `$HOME/.config/signalmail/config.ini`
  and removed the unused `--data-dir` option
- reorganized the application into importable modules and added package metadata
- added tests for configuration, attachments, email delivery, and message handling
- documented the current command-line options and installation steps
- preserved configurable forwarding templates, quote metadata, headers, exclusions, and Signal account selection

## [0.7.2] - 2021-08-04
- major improvements in robustness/error checking
- started to implement proposed new DBus attachment API
- added autoreply and autoattach functionality

## [0.7.1] - 2021-07-31
- cleaned up (and renamed) options
- cleaned up config.ini

## [0.7.0] - 2021-06-20
- first quick and dirty implementation (bumping version from signalbot to avoid conflict)



