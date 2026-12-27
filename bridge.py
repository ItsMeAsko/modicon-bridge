import asyncio
import http.server
import json
import os
import socketserver
import sys
import threading
import webbrowser

import websockets
from pymodbus.client import ModbusTcpClient

MODBUS_HOST = "127.0.0.1"
MODBUS_PORT = 502
HTTP_PORT = 8080
WS_PORT = 8765


def resource_path(filename: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, filename)


def start_http_server() -> None:
    html_file = resource_path("modicon_m340_plc_trainer_simulator.html")

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            if self.path in ("/", "/index.html", "/modicon_m340_plc_trainer_simulator.html"):
                with open(html_file, "rb") as f:
                    data = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            else:
                self.send_response(404)
                self.end_headers()

        def log_message(self, format, *args):
            pass

    with socketserver.TCPServer(("127.0.0.1", HTTP_PORT), Handler) as httpd:
        httpd.serve_forever()


async def ws_handler(websocket):
    client = ModbusTcpClient(MODBUS_HOST, port=MODBUS_PORT, timeout=1.0)
    connected = client.connect()
    await websocket.send(json.dumps({"type": "status", "modbus_connected": connected}))

    try:
        async for raw in websocket:
            msg = json.loads(raw)
            if msg.get("type") == "read_mw":
                addr = int(msg.get("addr", 0))
                count = int(msg.get("count", 16))
                if not client.connected:
                    client.connect()
                rr = client.read_holding_registers(address=addr, count=count)
                ok = rr is not None and not rr.isError()
                await websocket.send(json.dumps({
                    "type": "mw_data",
                    "addr": addr,
                    "ok": ok,
                    "values": rr.registers if ok else [],
                }))
    finally:
        client.close()


async def main() -> None:
    threading.Thread(target=start_http_server, daemon=True).start()
    url = f"http://127.0.0.1:{HTTP_PORT}"
    print(f"HTTP: {url} | WS: ws://127.0.0.1:{WS_PORT} | Modbus: {MODBUS_HOST}:{MODBUS_PORT}")
    webbrowser.open(url)
    async with websockets.serve(ws_handler, "127.0.0.1", WS_PORT):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
