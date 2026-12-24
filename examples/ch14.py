"""服务端写成功了，回执却丢了。重试之后会有几张申请单，取决于幂等键怎么用。
不联网，不调用模型，用内存里的 SQLite 当工单服务。"""
import json
import random
import sqlite3


class Service:
    """工单服务。lose_reply=True 时，写入已经提交，但回执在路上丢了，调用方看到的是超时。"""

    def __init__(self):
        self.db = sqlite3.connect(":memory:")
        self.db.execute("CREATE TABLE tickets(id INTEGER PRIMARY KEY, employee TEXT NOT NULL, key TEXT, body TEXT NOT NULL, UNIQUE(employee, key))")

    def submit(self, employee, payload, key=None, lose_reply=False):
        body = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        with self.db:                                         # 一个事务：要么都成功，要么都不算
            if key is None:                                   # 老接口：没有幂等键，来一次写一条
                ticket = self.db.execute("INSERT INTO tickets(employee, body) VALUES(?, ?)", (employee, body)).lastrowid
            else:
                self.db.execute("INSERT INTO tickets(employee, key, body) VALUES(?, ?, ?) ON CONFLICT(employee, key) DO NOTHING", (employee, key, body))
                ticket, saved = self.db.execute("SELECT id, body FROM tickets WHERE employee=? AND key=?", (employee, key)).fetchone()
                if saved != body:
                    raise ValueError("同一个幂等键对应了不同的内容")
        if lose_reply:                                        # 事务已经提交，下面的超时不会让它回滚
            raise TimeoutError("等待超时")
        return ticket

    def find(self, employee, key):
        row = self.db.execute("SELECT id FROM tickets WHERE employee=? AND key=?", (employee, key)).fetchone()
        return row[0] if row else None

    def count(self):
        return self.db.execute("SELECT count(*) FROM tickets").fetchone()[0]


PAYLOAD = {"library": "C", "level": "只读"}


def attempt(first_key, second_key):
    """第一次写成功但回执丢了，调用方超时后再提交一次。返回（重试拿到的单号，实际有几张单）。"""
    service = Service()
    try:
        service.submit("E1001", PAYLOAD, first_key, lose_reply=True)
    except TimeoutError:
        ticket = service.submit("E1001", PAYLOAD, second_key)
    return ticket, service.count()


def backoff(retry, base=0.5, cap=8.0, rng=random):
    """第 retry 次重试前等多久：上限按 0.5、1、2、4 秒翻倍，在 0 到上限之间随机取，避免大家同时重试。"""
    return rng.uniform(0, min(cap, base * 2 ** retry))


def safe_submit(service, employee, payload, key, can_query=True, supports_key=True):
    """超时之后怎么办，取决于下游给了什么能力。返回（状态，说明）。"""
    try:
        return "成功", f"申请单 #{service.submit(employee, payload, key if supports_key else None, lose_reply=True)}"
    except TimeoutError:
        pass
    if supports_key:                                          # 下游认幂等键：带着同一个键重试是安全的
        return "成功", f"带同一个键重试，拿到申请单 #{service.submit(employee, payload, key)}"
    if can_query:                                             # 下游能查：先查上一次到底成没成
        return "待核对", f"先查询，服务端现有 {service.count()} 张申请单，不再提交"
    return "结果不明", "不重试，记下这次请求，转人工核对，如实告诉用户"


if __name__ == "__main__":
    print("一　第一次写成功、回执丢了，超时后重试")
    for label, first, second in (("不带幂等键", None, None), ("每次请求换一个键", "K1", "K2"), ("重试沿用同一个键", "K1", "K1")):
        ticket, count = attempt(first, second)
        print(f"{label}：重试拿到 #{ticket}，实际有 {count} 张申请单")

    print("\n二　同一个键，内容却变了")
    service = Service()
    service.submit("E1001", PAYLOAD, "K1")
    try:
        service.submit("E1001", {"library": "C", "level": "写"}, "K1")
    except ValueError as error:
        print(f"拒绝：{error}。实际有 {service.count()} 张申请单")
    print(f"换一个员工用同样的键：申请单 #{service.submit('E2002', PAYLOAD, 'K1')}，互不影响")

    print("\n三　每次重试前等多久（秒）")
    rng = random.Random(7)
    print("、".join(f"{backoff(retry, rng=rng):.2f}" for retry in range(5)))

    print("\n四　下游的能力不同，超时后的做法不同")
    for label, options in (("支持幂等键", {}), ("不支持幂等键，但能查询", {"supports_key": False}),
                           ("不支持幂等键，也查不了", {"supports_key": False, "can_query": False})):
        status, note = safe_submit(Service(), "E1001", PAYLOAD, "K1", **options)
        print(f"{label}：{status}。{note}")
