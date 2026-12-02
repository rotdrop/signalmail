"""Helpers for Signal attachment representations."""

import os


def attachment_file(attachment, attachment_path):
    if isinstance(attachment, dict):
        return attachment["file"]
    if isinstance(attachment, tuple):
        return os.path.join(attachment_path, attachment[2])
    if isinstance(attachment, str):
        return attachment
    raise TypeError("Unsupported attachment type: {}".format(type(attachment).__name__))


def attachment_content_type(attachment, attachment_path, mime_detector=None):
    if isinstance(attachment, dict):
        with open(attachment_file(attachment, attachment_path), "rb") as stream:
            return attachment["contentType"], stream.read()
    if isinstance(attachment, tuple):
        content_type = attachment[0]
        with open(attachment_file(attachment, attachment_path), "rb") as stream:
            return content_type, stream.read()
    if isinstance(attachment, str):
        with open(attachment_file(attachment, attachment_path), "rb") as stream:
            raw_data = stream.read()
        if mime_detector is None:
            import magic

            mime_detector = magic.Magic(mime=True)
        content_type = mime_detector.from_buffer(raw_data)
        return content_type or "application/octet-stream", raw_data
    raise TypeError("Unsupported attachment type: {}".format(type(attachment).__name__))


def attachment_file_size(attachment, attachment_path):
    if isinstance(attachment, dict):
        return float(attachment["size"])
    if isinstance(attachment, tuple):
        return float(attachment[3])
    if isinstance(attachment, str):
        return float(os.path.getsize(attachment_file(attachment, attachment_path)))
    raise TypeError("Unsupported attachment type: {}".format(type(attachment).__name__))


def attachment_remote_name(attachment):
    if isinstance(attachment, dict):
        return attachment.get("fileName") or ""
    if isinstance(attachment, tuple):
        return attachment[1]
    if isinstance(attachment, str):
        return ""
    raise TypeError("Unsupported attachment type: {}".format(type(attachment).__name__))
