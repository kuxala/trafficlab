"""Serve the dashboard and read-only SUMO job status on localhost."""
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs):super().__init__(*args,directory=str(ROOT/'dist'),**kwargs)
    def do_GET(self):
        if self.path.split('?')[0]=='/local-run-status':
            path=ROOT.parent/'runs/rush_900k_s42/status.json'
            try:body=path.read_bytes()
            except FileNotFoundError:body=json.dumps({'stage':'not_started'}).encode()
            self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
        else:super().do_GET()
if __name__=='__main__':
    print('Tbilisi Routing Lab: http://localhost:8765',flush=True)
    ThreadingHTTPServer(('127.0.0.1',8765),Handler).serve_forever()
