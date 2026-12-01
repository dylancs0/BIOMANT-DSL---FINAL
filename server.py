from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
import os,json
from engine import analyze
class Handler(SimpleHTTPRequestHandler):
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
