"""python -m dashboard [--port 8766] [--no-open]: serve the dashboard on this machine only and open it."""
import argparse
import socket
import sys
import threading
import webbrowser

import uvicorn

parser = argparse.ArgumentParser(description="Painel do projeto: gerar e explorar o dataset sintético.")
parser.add_argument("--port", type=int, default=8766)
parser.add_argument("--no-open", action="store_true", help="não abrir o navegador")
args = parser.parse_args()
url = f"http://127.0.0.1:{args.port}"
with socket.socket() as probe:
    if probe.connect_ex(("127.0.0.1", args.port)) == 0:  # already running: just show it
        print(f"O painel já está rodando em {url}")
        if not args.no_open:
            webbrowser.open(url)
        sys.exit(0)
if not args.no_open:
    threading.Timer(1.0, webbrowser.open, [url]).start()
print(f"Painel em {url}  (Ctrl+C para parar)")
uvicorn.run("dashboard.app:app", host="127.0.0.1", port=args.port, log_level="warning")
