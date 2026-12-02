"""Regression: stale browser validators must not hide a new deployment."""
from functools import partial
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen
import unittest

from server import Handler, ThreadingHTTPServer


class StaticCacheTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(root)))
        cls.worker = Thread(target=cls.server.serve_forever, daemon=True)
        cls.worker.start()
        cls.base = f'http://127.0.0.1:{cls.server.server_port}'

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join()

    def test_cached_timestamp_cannot_return_stale_page_or_assets(self):
        for path in ('index.html', 'demo.js', 'demo.css'):
            with self.subTest(path=path):
                with urlopen(self.base + '/' + path) as response:
                    self.assertIsNone(response.headers['Last-Modified'])
                    self.assertIsNone(response.headers['ETag'])
                    expected = response.read()
                request = Request(self.base + '/' + path, headers={'If-Modified-Since': 'Wed, 01 Jan 2098 00:00:00 GMT'})
                with urlopen(request) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.headers['Cache-Control'], 'no-store')
                    self.assertEqual(response.read(), expected)

    def test_head_has_same_cache_policy(self):
        request = Request(self.base + '/', method='HEAD', headers={'If-Modified-Since': 'Wed, 01 Jan 2098 00:00:00 GMT'})
        with urlopen(request) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.assertEqual(response.read(), b'')


if __name__ == '__main__':
    unittest.main()
