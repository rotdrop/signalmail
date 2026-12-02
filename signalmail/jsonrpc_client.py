"""signal-cli's newline-delimited JSON-RPC Unix socket interface."""

import json
import os
import socket
from collections import deque


class SignalRpcError(Exception):
    """The signal-cli connection or a JSON-RPC request failed."""


class SignalRpcResponseError(SignalRpcError):
    """signal-cli returned an error for a request."""


class SignalRpcClient:
    def __init__(self, settings):
        self.settings = settings
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            path = os.path.expanduser(os.path.expandvars(settings.rpc_socket))
            self.socket.connect(path)
            self.stream = self.socket.makefile("rb")
        except OSError:
            self.socket.close()
            raise
        self.pending = deque()
        self.next_id = 0

    def close(self):
        self.stream.close()
        self.socket.close()

    def _read(self):
        line = self.stream.readline()
        if not line:
            raise SignalRpcError("signal-cli JSON-RPC connection closed")
        try:
            message = json.loads(line)
        except (ValueError, UnicodeDecodeError) as error:
            raise SignalRpcError("Invalid JSON-RPC message from signal-cli") from error
        if not isinstance(message, dict):
            raise SignalRpcError("Invalid JSON-RPC message from signal-cli")
        return message

    def request(self, method, params=None):
        self.next_id += 1
        request_id = self.next_id
        parameters = dict(params or {})
        parameters["account"] = self.settings.signal_number
        request = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": parameters,
        }
        self.socket.sendall((json.dumps(request) + "\n").encode("utf-8"))
        while True:
            message = self._read()
            if message.get("method") == "receive":
                self.pending.append(message)
                continue
            if message.get("id") != request_id:
                raise SignalRpcError("Unexpected JSON-RPC response: {}".format(message))
            if "error" in message:
                raise SignalRpcResponseError("{}: {}".format(method, message["error"]))
            if "result" not in message:
                raise SignalRpcError("{}: response has no result".format(method))
            return message["result"]

    def events(self):
        while True:
            message = self.pending.popleft() if self.pending else self._read()
            if message.get("method") != "receive":
                raise SignalRpcError("Unexpected JSON-RPC message: {}".format(message))
            params = message.get("params") or {}
            yield params.get("result", params)

    def contact_name(self, recipient):
        if not recipient:
            return ""
        contacts = self.request(
            "listContacts", {"recipient": [recipient], "allRecipients": True}
        )
        if not contacts:
            return ""
        contact = contacts[0]
        profile = contact.get("profile") or {}
        return contact.get("name") or " ".join(
            part for part in (profile.get("givenName"), profile.get("familyName")) if part
        )

    def set_contact_name(self, recipient, name):
        self.request("updateContact", {"recipient": recipient, "name": name})

    def send_message(self, recipient, message, attachment):
        params = {"recipient": [recipient], "message": message}
        if attachment:
            params["attachment"] = [attachment]
        result = self.request("send", params)
        for item in result.get("results", []):
            if item.get("type") != "SUCCESS":
                raise SignalRpcResponseError("send: {}".format(item))
