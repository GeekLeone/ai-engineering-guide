import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import ch07 as r
import ch09 as a
import ch14 as w


class Writes(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "t.db"
        w.setup(self.db)

    def post(self, body, tenant="T", actor="Lin"):
        return w.submit(self.db, tenant, actor, "K", body)

    def test_lost_reply(self):
        self.assertEqual(w.run("K", "K"), (1, 1))
        self.assertEqual(w.run(None, None), (2, 2))
        self.assertEqual(w.run("K", "X"), (2, 2))

    def test_race(self):
        with ThreadPoolExecutor(max_workers=8) as p:
            results = list(p.map(self.post, [{"project": "B"}] * 24))
        self.assertEqual(set(results), {1})

    def test_conflict(self):
        self.post({"project": "B"})
        with self.assertRaises(ValueError):
            self.post({"project": "C"})

    def test_scope(self):
        self.assertEqual(len({self.post({}), self.post({}, "U"),
                              self.post({}, actor="Hao")}), 3)

    def test_order(self):
        self.assertEqual(self.post({"b": 2, "a": 1}), self.post({"a": 1, "b": 2}))


class Grounding(unittest.TestCase):
    def test_tenure(self):
        from datetime import date
        self.assertEqual(r.tenure(date(2025, 3, 10), date(2026, 12, 24)), (1, 9))
        self.assertEqual(r.tenure(date(2025, 12, 30), date(2026, 12, 24)), (0, 11))
        self.assertEqual(r.tenure(date(2016, 12, 24), date(2026, 12, 24)), (10, 0))

    def test_verify(self):
        results = [r.verify(reply, r.MATERIALS)[0] for _, reply in r.SAMPLES]
        self.assertEqual(results, [True, False, True, False])
        self.assertFalse(r.verify("不是 JSON", r.MATERIALS)[0])
        self.assertFalse(r.verify('{"answer": "x", "citations": [{"id": 9, "quote": "x"}]}', r.MATERIALS)[0])

    def test_deliver(self):
        self.assertIn("转给人事", r.deliver(r.SAMPLES[1][1], r.MATERIALS))
        self.assertIn("10 天", r.deliver(r.SAMPLES[0][1], r.MATERIALS))


class Loop(unittest.TestCase):
    def test_success(self):
        self.assertEqual(a.run(a.normal)[0], "完成")

    def test_budget(self):
        self.assertEqual(a.run(a.normal, budget=2)[0], "预算耗尽")

    def test_stop(self):
        self.assertEqual(a.run(lambda _: ("finish", ""))[0], "拒绝提前结束")

    def test_invalid(self):
        for bad in [None, ("submit", "B"), ("read", 3), ([], ""), "read"]:
            self.assertEqual(a.run(lambda _: bad)[0], "非法动作")

    def test_repeat(self):
        calls = []
        def spy(doc):
            calls.append(doc)
            return a.read(doc)
        status, _ = a.run(lambda f: ("read", " p1 " if f else "P1"), tool=spy)
        self.assertEqual((status, calls), ("无进展", ["P1"]))

    def test_no_progress(self):
        seq = iter(["P9", "P8"])
        self.assertEqual(a.run(lambda _: ("read", next(seq)))[0], "无进展")

    def test_deadline(self):
        ticks = iter([0, 0, 1, 6])
        self.assertEqual(a.run(a.normal, clock=lambda: next(ticks))[0], "超时")

    def test_network(self):
        def fail(doc):
            raise TimeoutError
        self.assertEqual(a.run(a.normal, tool=fail)[0], "超时")


if __name__ == "__main__":
    unittest.main()
