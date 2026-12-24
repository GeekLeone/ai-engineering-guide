from concurrent.futures import ThreadPoolExecutor
from tempfile import TemporaryDirectory
from threading import Barrier
from pathlib import Path
from contextlib import closing
import sqlite3
from fastapi import FastAPI, HTTPException, Response
from fastapi.testclient import TestClient
from pydantic import BaseModel

app = FastAPI()

class RequestBody(BaseModel):
    op: str
    project: str

@app.post("/tickets")
def create(body: RequestBody, response: Response):
    if not body.op.strip() or not body.project.strip():
        raise HTTPException(422)
    with closing(sqlite3.connect(path)) as db, db:
        cur = db.execute("INSERT INTO ticket(op, project) VALUES (?, ?) "
                         "ON CONFLICT(op) DO NOTHING", (body.op, body.project))
        number, old = db.execute("SELECT id,project FROM ticket WHERE op=?",
                                 (body.op,)).fetchone()
        if old != body.project:
            raise HTTPException(409)
        response.status_code = 201 if cur.rowcount else 200
        return {"id": number}

@app.get("/tickets/{number}")
def query(number: int):
    with closing(sqlite3.connect(path)) as db:
        row = db.execute("SELECT project FROM ticket WHERE id=?", (number,)).fetchone()
        if row is None:
            raise HTTPException(404)
        return {"project": row[0]}

with TemporaryDirectory() as folder:
    path = Path(folder) / "tickets.db"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE ticket(id INTEGER PRIMARY KEY, op TEXT UNIQUE NOT NULL, project TEXT NOT NULL)")
    gate = Barrier(2)
    def post(_):
        with TestClient(app) as client:
            gate.wait(timeout=5)
            r = client.post("/tickets", json={"op":"K1","project":"B"})
            return r.status_code, r.json()["id"]
    with ThreadPoolExecutor(2) as pool:
        results = sorted(pool.map(post, range(2)))
    print("并发响应", results)
    assert results == [(200,1),(201,1)]
    with TestClient(app) as client:
        print("查询工单 1", client.get("/tickets/1").json())
        print("同键改项目", client.post("/tickets", json={"op":"K1","project":"C"}).status_code)
    with closing(sqlite3.connect(path)) as db:
        print("数据库行数", db.execute("SELECT count(*) FROM ticket").fetchone()[0])
