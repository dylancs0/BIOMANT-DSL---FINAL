from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import os,json
from engine import analyze
class Handler(SimpleHTTPRequestHandler):
    def send_head(self):
        # Deployment bundles can preserve the same mtime across releases.
        # Do not let that timestamp validate an older HTML/JS/CSS response.
        if 'If-Modified-Since' in self.headers:
            del self.headers['If-Modified-Since']
        return super().send_head()

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()

    def send_header(self, keyword, value):
        # Also remove validators from the response: Vercel can apply its own
        # conditional-response processing after the Python handler returns.
        if keyword.lower() in ('last-modified', 'etag'):
            return
        super().send_header(keyword, value)

    def do_POST(self):
        # Vercel rewrites /analyze to /api/analyze; accept both entry paths.
        if self.path not in ('/analyze', '/api/analyze'): self.send_error(404);return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n<0 or n>8*1024*1024: self.send_error(413);return
            data=json.loads(self.rfile.read(n)); result=analyze(data['text']);body=json.dumps(result).encode()
            self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body)
        except (ValueError,KeyError,TypeError):self.send_error(400)
if __name__=='__main__':
    os.chdir(Path(__file__).parent);print('Abrir http://127.0.0.1:8000');ThreadingHTTPServer(('127.0.0.1',8000),Handler).serve_forever()
