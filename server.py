#!/usr/bin/env python3
"""Run the site locally: python3 server.py  ->  http://127.0.0.1:5000
Refreshes data/news.json on start and then every 30 minutes. Standard library only."""
import subprocess, sys, threading, time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def refresh():
    subprocess.run([sys.executable, str(ROOT / "scripts" / "fetch_news.py")], check=False)

def loop():
    while True:
        time.sleep(1800)
        refresh()

if __name__ == "__main__":
    refresh()
    threading.Thread(target=loop, daemon=True).start()
    srv = ThreadingHTTPServer(("127.0.0.1", 5000), partial(SimpleHTTPRequestHandler, directory=str(ROOT)))
    print("Open http://127.0.0.1:5000  (Ctrl+C to stop)")
    srv.serve_forever()
