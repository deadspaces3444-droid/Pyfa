"""Local integration checks for the web Python/SQLite API; no external EVE requests."""
import json
import os
from io import BytesIO
from urllib.error import URLError
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from web_client.server import Handler
from web_client.battle_reports import _fetch


class WebApiTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"PYFA_WEB_DB": os.path.join(self.temp.name, "fits.sqlite3")})
        self.env.start()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = "http://127.0.0.1:%s" % self.httpd.server_address[1]

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        self.env.stop()
        self.temp.cleanup()

    def request_json(self, path, method="GET", body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = Request(self.base + path, data=data, method=method,
                      headers={"Content-Type": "application/json"} if data else {})
        with urlopen(req, timeout=5) as response:
            return json.loads(response.read().decode())

    def test_fit_crud_persists_to_sqlite(self):
        self.assertEqual(self.request_json("/api/fits")["fits"], [])
        result = self.request_json("/api/fits", "POST", {"id": "test-fit", "raw": "[Rifter, Test]\n200mm AutoCannon I"})
        self.assertEqual(result["fit"]["ship"], "Rifter")
        self.assertEqual(self.request_json("/api/fits")["fits"][0]["name"], "Test")
        self.assertTrue(self.request_json("/api/fits/test-fit", "DELETE")["deleted"])
        self.assertEqual(self.request_json("/api/fits")["fits"], [])

    def test_invalid_fit_and_non_https_report_are_rejected(self):
        with self.assertRaises(HTTPError) as error:
            self.request_json("/api/fits", "POST", {"id": "bad", "raw": "not an EFT fit"})
        self.assertEqual(error.exception.code, 400)
        with self.assertRaises(HTTPError) as error:
            self.request_json("/api/reports/load", "POST", {"url": "http://example.invalid/"})
        self.assertEqual(error.exception.code, 422)

    @patch("web_client.battle_reports.urlopen")
    def test_zkillboard_tls_eof_retries_www_host(self, urlopen_mock):
        urlopen_mock.side_effect = [URLError("TLS EOF"), BytesIO(b"[]")]
        result = _fetch("https://zkillboard.com/api/related/31002026/202612182000/")
        self.assertEqual(result, [])
        self.assertIn("www.zkillboard.com/api/related/31002026/202612182000/", urlopen_mock.call_args.args[0].full_url)

    def test_server_does_not_publish_python_source(self):
        with self.assertRaises(HTTPError) as error:
            urlopen(self.base + "/server.py", timeout=5)
        self.assertEqual(error.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
