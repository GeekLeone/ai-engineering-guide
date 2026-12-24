import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import ch07 as r
import ch08 as t8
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


class Tools(unittest.TestCase):
    def run_calls(self, index, employee="E1001"):
        log = []
        messages = t8.execute({"employee_id": employee}, t8.PROPOSALS[index][1], log)
        return [__import__("json").loads(m["content"]) for m in messages], log

    def test_own_ticket(self):
        results, log = self.run_calls(0)
        self.assertTrue(results[0]["ok"])
        self.assertEqual(log[0]["tool"], "get_ticket")

    def test_made_up_arguments(self):
        self.assertEqual(self.run_calls(1)[0][0]["error"], "bad_argument")
        self.assertEqual(self.run_calls(2)[0][0]["error"], "not_found")

    def test_other_persons_ticket(self):
        self.assertEqual(self.run_calls(3)[0][0]["error"], "not_found")
        self.assertTrue(self.run_calls(3, "E2002")[0][0]["ok"])

    def test_every_call_gets_a_result(self):
        results, log = self.run_calls(4)
        self.assertEqual(len(results), 2)
        self.assertEqual(len(log), 2)

    def test_unknown_tool_and_bad_json(self):
        calls = [{"id": "a", "function": {"name": "reset_password", "arguments": "{}"}},
                 {"id": "b", "function": {"name": "get_ticket", "arguments": "{oops"}}]
        messages = t8.execute({"employee_id": "E1001"}, calls, [])
        self.assertIn("unknown_tool", messages[0]["content"])
        self.assertIn("bad_argument", messages[1]["content"])


class Loop(unittest.TestCase):
    session = {"employee_id": "E1001"}

    def go(self, decide, **options):
        return a.run(decide, self.session, "问题", **options)

    def test_real_trajectory_completes(self):
        status, answer, trace = self.go(a.script(*a.REAL))
        self.assertEqual((status, len(trace)), ("完成", 3))

    def test_same_call_is_executed_once(self):
        executed = []

        def spy(session, arguments):
            executed.append(arguments)
            return a.get_ticket(session, arguments)
        status, _, trace = self.go(a.script([("get_ticket", {"ticket_id": "T-1042"})]), tools={**a.TOOLS, "get_ticket": spy})
        self.assertEqual((status, len(executed), len(trace)), ("没有进展", 1, 4))

    def test_never_found_stops(self):
        self.assertEqual(self.go(a.never_found)[0], "没有进展")

    def test_ungrounded_answer_is_replaced(self):
        status, answer, _ = self.go(a.script("T-1042 已经修好了。"))
        self.assertEqual((status, answer), ("回答没有依据", a.FALLBACK))

    def test_broken_pagination_stops(self):
        pages = a.script(*[[("list_my_tickets", {"page": n})] for n in range(1, 50)])
        status, _, trace = self.go(pages, tools={**a.TOOLS, "list_my_tickets": a.broken_pages})
        self.assertEqual((status, len(trace)), ("没有进展", 4))

    def test_progress_resets_the_counter(self):
        steps = [[("search_policy", {"query": "差旅"})], [("search_policy", {"query": "住宿"})],
                 [("list_my_tickets", {})], [("search_policy", {"query": "餐补"})], [("search_policy", {"query": "打车"})],
                 [("get_ticket", {"ticket_id": "T-1042"})], "T-1042 在处理中。"]
        self.assertEqual(self.go(a.script(*steps))[0], "完成")

    def test_request_limit(self):
        self.assertEqual(self.go(a.script(*a.REAL), max_requests=2)[0], "步数用完")


if __name__ == "__main__":
    unittest.main()
