"""实验 18：模拟服务端已提交，客户端没有收到响应。"""
import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


def setup(db):
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("""
            CREATE TABLE tickets(
                id INTEGER PRIMARY KEY, tenant TEXT NOT NULL,
                actor TEXT NOT NULL, op TEXT, body TEXT NOT NULL,
                UNIQUE(tenant, actor, op)
            )
        """)


def submit(db, tenant, actor, op, payload, drop=False):
    # op=None 只用来演示旧接口，SQLite 的唯一约束允许多个 NULL。
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    with closing(sqlite3.connect(db, timeout=5)) as conn, conn:
        if op is None:
            ticket = conn.execute(
                "INSERT INTO tickets(tenant,actor,body) VALUES(?,?,?)",
                (tenant, actor, body)).lastrowid
        else:
            if not isinstance(op, str) or not op.strip():
                raise ValueError("缺少操作标识")
            key = (tenant, actor, op)
            conn.execute("""
                INSERT INTO tickets(tenant,actor,op,body) VALUES(?,?,?,?)
                ON CONFLICT(tenant,actor,op) DO NOTHING
            """, (*key, body))
            ticket, old_body = conn.execute("""
                SELECT id, body FROM tickets
                WHERE tenant=? AND actor=? AND op=?
            """, key).fetchone()
            if old_body != body:
                raise ValueError("同一个操作标识绑定了不同的申请")
    # 已退出事务，下面的异常不会回滚工单。
    if drop:
        raise TimeoutError("提交成功后响应丢失")
    return ticket


def run(first, second):
    with TemporaryDirectory() as folder:
        db = Path(folder) / "service.db"
        setup(db)
        body = {"project": "B", "role": "reader"}
        try:
            submit(db, "T", "Lin", first, body, drop=True)
        except TimeoutError:
            ticket = submit(db, "T", "Lin", second, body)
        with closing(sqlite3.connect(db)) as conn:
            count = conn.execute("SELECT count(*) FROM tickets").fetchone()[0]
        return ticket, count


if __name__ == "__main__":
    for label, a, b in [("无标识", None, None), ("每次换标识", "K1", "K2"),
                        ("复用标识", "K1", "K1")]:
        ticket, count = run(a, b)
        print(f"{label} | 重试返回 #{ticket} | 实际工单 {count}")
