import tempfile
import unittest
from pathlib import Path

from signalmail.attachments import (
    attachment_content_type,
    attachment_file,
    attachment_file_size,
    attachment_remote_name,
)


class AttachmentTests(unittest.TestCase):
    def test_tuple_metadata_uses_signal_attachment_directory(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            attachment_dir = Path(temporary_directory)
            (attachment_dir / "blob").write_bytes(b"payload")
            attachment = ("text/plain", "notes.txt", "blob", "7")

            self.assertEqual(
                attachment_file(attachment, str(attachment_dir) + "/"),
                str(attachment_dir / "blob"),
            )
            self.assertEqual(
                attachment_content_type(
                    attachment, str(attachment_dir) + "/"
                ),
                ("text/plain", b"payload"),
            )
            self.assertEqual(
                attachment_file_size(attachment, ""), 7.0
            )
            self.assertEqual(attachment_remote_name(attachment), "notes.txt")

    def test_file_attachment_guesses_type_and_size(self):
        class MimeDetector:
            def from_buffer(self, data):
                self.data = data
                return "application/example"

        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "upload"
            path.write_bytes(b"content")
            detector = MimeDetector()

            self.assertEqual(
                attachment_content_type(str(path), "", detector),
                ("application/example", b"content"),
            )
            self.assertEqual(detector.data, b"content")
            self.assertEqual(attachment_file_size(str(path), ""), 7.0)
            self.assertEqual(attachment_remote_name(str(path)), "")

    def test_unknown_attachment_type_is_rejected(self):
        with self.assertRaises(TypeError):
            attachment_file(object(), "")

    def test_api_v2_dict_attachment_metadata(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            path = Path(temporary_directory) / "payload"
            path.write_bytes(b"payload")
            attachment = {
                "file": str(path),
                "contentType": "text/plain",
                "size": 7,
                "fileName": "payload.txt",
            }

            self.assertEqual(
                attachment_content_type(attachment, ""),
                ("text/plain", b"payload"),
            )
            self.assertEqual(attachment_file_size(attachment, ""), 7)
            self.assertEqual(attachment_remote_name(attachment), "payload.txt")
