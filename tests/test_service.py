"""Exercise the write path without sending a request."""
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/litematic-service/scripts"))
import service


def response(body, code=200):
    reply = requests.Response()
    reply.status_code = code
    reply._content = body
    reply._content_consumed = True
    return reply


class Service(unittest.TestCase):
    @patch.object(service.session, "request")
    def test_oversize(self, request):
        request.return_value = response(b'{"error":"volume"}', 413)
        with self.assertRaisesRegex(RuntimeError, "413 volume"):
            service.call("upload", files={"litematic": b""})

    @patch.object(service.time, "sleep")
    @patch.object(service.session, "request")
    def test_upload_poll_download(self, request, sleep):
        payload = io.BytesIO()
        with zipfile.ZipFile(payload, "w") as z:
            z.writestr("sample.txt", "ok")
        request.side_effect = [
            response(b'{"task_id":"sample"}'), response(b'{"status":"queued"}'),
            response(b'{"status":"rendering"}'), response(b'{"status":"complete"}'),
            response(payload.getvalue()),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "sample.litematic"
            dst = Path(tmp) / "result.zip"
            src.touch()
            with patch.object(sys, "argv", ["service", "--upload", str(src), "--zip", str(dst)]):
                service.main()
            self.assertEqual(dst.read_bytes(), payload.getvalue())
        self.assertEqual(sleep.call_count, 2)
        self.assertEqual(request.call_args_list[0].args, ("POST", service.BASE + "upload"))
        self.assertEqual(request.call_args.args, ("GET", service.BASE + "sample/download/zip"))
