"""Starts the website on this computer and opens the browser."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser

ROOT = Path(__file__).resolve().parent.parent
PORT_FILE = ROOT/'data'/'site.port'
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # never send localhost to a proxy


def healthy(port):
    try:
        with OPENER.open(f'http://127.0.0.1:{port}/_stcore/health', timeout=1) as reply:
            return reply.status == 200
    except OSError:
        return False


def free_port():
    for port in range(8501, 8600):
        with socket.socket() as probe:
            try:
                probe.bind(('127.0.0.1', port))
                return port
            except OSError:
                continue
    raise SystemExit('找不到可用的連接埠。')


def show(port):
    if not os.environ.get('CSAE_NOBROWSER'):
        webbrowser.open(f'http://127.0.0.1:{port}')


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if PORT_FILE.exists():
        port = PORT_FILE.read_text().strip()
        if port.isdigit() and healthy(port):
            show(port)
            return 0
    port = free_port()
    print('網站啟動中，請稍候…', flush=True)
    site = subprocess.Popen([sys.executable, '-m', 'streamlit', 'run', 'app.py', '--server.port', str(port)],
                            cwd=ROOT, stdout=subprocess.DEVNULL)
    try:
        deadline = time.time() + 180
        while not healthy(port):
            if site.poll() is not None or time.time() > deadline:
                site.kill()
                print('網站無法啟動，請重新執行「安裝.bat」。')
                return 1
            time.sleep(.5)
        PORT_FILE.write_text(str(port))
        print(f'網站已啟動：http://127.0.0.1:{port}\n使用時請保留這個視窗，關閉視窗即可結束網站。', flush=True)
        show(port)
        return 1 if site.wait() else 0
    except KeyboardInterrupt:
        site.terminate()
        return 0
    finally:
        PORT_FILE.unlink(missing_ok=True)


if __name__ == '__main__':
    sys.exit(main())
