import json
import sqlite3
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread
from urllib.request import urlopen

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/tickets?page=1":
            self.send_error(404)
            return
        data = {"items": [[1, "Lin"], [2, "Yu"], [3, "Lin"]], "next": 2}
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

with HTTPServer(("127.0.0.1", 0), Handler) as server:
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urlopen(f"http://127.0.0.1:{server.server_port}/tickets?page=1", timeout=3) as res:
            page = json.load(res)
            print("HTTP", res.status, "下一页", page["next"])
    finally:
        server.shutdown()
        thread.join()
db = sqlite3.connect(":memory:")
db.execute("CREATE TABLE tickets(id INTEGER PRIMARY KEY, owner TEXT)")
db.executemany("INSERT INTO tickets VALUES (?,?)", page["items"])
rows = db.execute("SELECT id FROM tickets WHERE owner=? ORDER BY id", ("Lin",))
print("本页 Lin 的工单", [r[0] for r in rows])
db.close()
