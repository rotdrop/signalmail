import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path

from signalmail.config import Settings
from signalmail.handlers import SignalMessageHandler
from signalmail.jsonrpc_client import SignalRpcClient, SignalRpcError


def settings(path):
    return Settings(
        signal_number="+999", rpc_socket=str(path), contacts=(("+123", "Alice"),),
        delete_attachments=False, mail_from="a@example.com", mail_subject="Signal",
        recipients="b@example.com", smtp_server="localhost", smtp_user="a",
        smtp_password="b",
    )


def notification(text):
    return {"jsonrpc": "2.0", "method": "receive", "params": {
        "account": "+999", "envelope": {
            "sourceNumber": "+123", "sourceName": "Sender", "timestamp": 1630000000000,
            "dataMessage": {"timestamp": 1630000000000, "message": text},
        },
    }}


class JsonRpcTests(unittest.TestCase):
    def test_interleaved_notifications_and_responses_are_forwarded_in_order(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "socket"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(path))
            server.listen()
            requests = []
            failures = []

            def serve():
                try:
                    with server.accept()[0] as connection:
                        stream = connection.makefile("rb")
                        connection.sendall((json.dumps(notification("first")) + "\n").encode())
                        request = json.loads(stream.readline())
                        requests.append(request)
                        connection.sendall((json.dumps(notification("second")) + "\n").encode())
                        response = {"jsonrpc": "2.0", "id": request["id"], "result": []}
                        connection.sendall((json.dumps(response) + "\n").encode())
                        request = json.loads(stream.readline())
                        requests.append(request)
                        response = {"jsonrpc": "2.0", "id": request["id"], "result": {}}
                        connection.sendall((json.dumps(response) + "\n").encode())
                        stream.close()
                except Exception as error:
                    failures.append(error)
                finally:
                    server.close()

            thread = threading.Thread(target=serve)
            thread.start()
            forwarded = []
            handler = SignalMessageHandler(
                settings(path),
                email_sender=lambda settings, message, attachments, **kwargs: forwarded.append(message),
            )
            try:
                with self.assertRaisesRegex(SignalRpcError, "connection closed"):
                    handler.run()
            finally:
                thread.join(timeout=5)
            self.assertFalse(thread.is_alive())
            self.assertEqual(failures, [])
            self.assertEqual([request["method"] for request in requests], ["listContacts", "updateContact"])
            self.assertEqual(requests[0]["params"]["account"], "+999")
            self.assertEqual(requests[1]["params"]["recipient"], "+123")
            self.assertEqual(len(forwarded), 2)
            self.assertIn("first", forwarded[0])
            self.assertIn("second", forwarded[1])

    def test_errors_and_partial_send_failures_are_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "socket"
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(str(path))
            server.listen()

            def serve():
                with server.accept()[0] as connection:
                    stream = connection.makefile("rb")
                    request = json.loads(stream.readline())
                    response = {"jsonrpc": "2.0", "id": request["id"], "result": {
                        "timestamp": 1, "results": [{"type": "NETWORK_FAILURE"}],
                    }}
                    connection.sendall((json.dumps(response) + "\n").encode())
                    request = json.loads(stream.readline())
                    response = {"jsonrpc": "2.0", "id": request["id"],
                                "error": {"code": -1, "message": "failed"}}
                    connection.sendall((json.dumps(response) + "\n").encode())
                    stream.close()
                server.close()

            thread = threading.Thread(target=serve)
            thread.start()
            client = SignalRpcClient(settings(path))
            try:
                with self.assertRaisesRegex(SignalRpcError, "NETWORK_FAILURE"):
                    client.send_message("+123", "hello", "")
                with self.assertRaisesRegex(SignalRpcError, "failed"):
                    client.request("listContacts")
            finally:
                client.close()
                thread.join(timeout=5)
            self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()
