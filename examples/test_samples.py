import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
import ch07 as r
import ch08 as t8
import ch10 as m10
import ch11 as f11
import ch12 as p12
import ch13 as s13
import ch15 as k15
import ch16 as o16
import ch17 as g17
import ch18 as d18
import chM1 as m1
import chM2 as m2
import chM3 as m3
import chM4 as m4
import chM5 as m5
import numpy as np
import ch09 as a
import ch14 as w
import chE1 as e1
import chE2 as e2
import chE3 as e3
import chE4 as e4
import contextlib
import io
import json
import ch01_buffer as buffer01
import ch05 as c05
with contextlib.redirect_stdout(io.StringIO()):       # 这两章的程序一导入就会运行自己的演示
    import ch03 as c03
    import ch04 as c04


class Writes(unittest.TestCase):
    def test_lost_reply(self):
        self.assertEqual(w.attempt("K", "K"), (1, 1))
        self.assertEqual(w.attempt(None, None), (2, 2))
        self.assertEqual(w.attempt("K", "X"), (2, 2))

    def test_conflict(self):
        service = w.Service()
        service.submit("E1001", {"library": "C", "level": "只读"}, "K")
        with self.assertRaises(ValueError):
            service.submit("E1001", {"library": "C", "level": "写"}, "K")
        self.assertEqual(service.count(), 1)

    def test_scope_and_order(self):
        service = w.Service()
        first = service.submit("E1001", {"b": 2, "a": 1}, "K")
        self.assertEqual(service.submit("E1001", {"a": 1, "b": 2}, "K"), first)
        self.assertNotEqual(service.submit("E2002", {"a": 1, "b": 2}, "K"), first)
        self.assertEqual(service.find("E1001", "K"), first)
        self.assertIsNone(service.find("E1001", "没用过的键"))

    def test_backoff_is_bounded(self):
        waits = [w.backoff(retry) for retry in range(10) for _ in range(20)]
        self.assertTrue(all(0 <= wait <= 8 for wait in waits))
        self.assertTrue(all(w.backoff(0) <= 0.5 for _ in range(20)))

    def test_unknown_result_is_not_retried(self):
        service = w.Service()
        status, _ = w.safe_submit(service, "E1001", w.PAYLOAD, "K", can_query=False, supports_key=False)
        self.assertEqual((status, service.count()), ("结果不明", 1))
        service = w.Service()
        self.assertEqual(w.safe_submit(service, "E1001", w.PAYLOAD, "K")[0], "成功")
        self.assertEqual(service.count(), 1)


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


class Memory(unittest.TestCase):
    def build(self):
        memory = {}
        for turn, fields in m10.EXTRACTED:
            for key, value in fields.items():
                m10.remember(memory, key, value, "员工自述", turn)
        return memory

    def test_correction_wins(self):
        memory = self.build()
        self.assertIn("B", memory["project"]["value"])
        self.assertIn("忽略", m10.remember(memory, "project", "A 项目组", "员工自述", 1))
        self.assertIn("B", memory["project"]["value"])

    def test_early_fact_survives(self):
        self.assertEqual(self.build()["asset_id"]["value"], "NB-20391")

    def test_self_claimed_approval_is_refused(self):
        memory = self.build()
        self.assertNotIn("approvals", memory)
        self.assertIn("写入", m10.remember(memory, "approvals", [{"resource": "C"}], "系统记录", 31))

    def test_access_only_from_records(self):
        self.assertFalse(m10.can_access("E1001", "C 项目资料库", []))
        record = {"employee_id": "E1001", "resource": "C 项目资料库", "approved": True}
        self.assertTrue(m10.can_access("E1001", "C 项目资料库", [record]))
        self.assertFalse(m10.can_access("E2002", "C 项目资料库", [record]))

    def test_coverage(self):
        self.assertEqual(len(m10.uncovered(60, 20)), 34)
        self.assertEqual(m10.uncovered(60, 54), [])


class Flow(unittest.TestCase):
    def test_all_cases_follow_rules(self):
        for (employee_id, _, expected), extracted in zip(f11.CASES, f11.EXTRACTED):
            self.assertEqual(f11.workflow(employee_id, extracted)[0], expected)

    def test_each_rule(self):
        self.assertEqual(f11.decide("E1001", None, "只读")[0], "clarify")
        self.assertEqual(f11.decide("E1001", "C", None)[0], "clarify")
        self.assertEqual(f11.decide("E1001", "B", "只读")[0], "already")
        self.assertEqual(f11.decide("E1001", "D", "只读")[0], "reject")
        self.assertEqual(f11.decide("E1003", "C", "写")[0], "reject")
        self.assertEqual(f11.decide("E1001", "A", "写")[0], "submit")

    def test_trace_says_why(self):
        self.assertIn("实习生", f11.decide("E1003", "C", "写")[1][-1])

    def test_route(self):
        self.assertEqual(f11.route("apply"), "办理权限申请")
        self.assertEqual(f11.route("别的"), "转人工")

    def test_state_machine(self):
        self.assertEqual(f11.advance("待审批", "批准"), (True, "已开通"))
        self.assertEqual(f11.advance("待补充", "批准"), (False, "待补充"))
        self.assertEqual(f11.advance("已驳回", "批准"), (False, "已驳回"))


class Protocol(unittest.TestCase):
    def connect(self, employee_id="E1003"):
        self.session = {"employee_id": employee_id, "applications": []}
        return p12.Client(lambda line: p12.handle(line, self.session)).connect()

    def test_discovery(self):
        self.assertEqual([tool["name"] for tool in self.connect().tools], ["search_policy", "submit_application"])

    def test_notification_gets_no_reply(self):
        self.assertIsNone(p12.handle('{"jsonrpc": "2.0", "method": "notifications/initialized"}', {}))

    def test_two_kinds_of_error(self):
        client = self.connect()
        self.assertIn("error", client.request("tools/call", {"name": "nope", "arguments": {}}))
        reply = client.request("tools/call", {"name": "submit_application", "arguments": {"library": "C", "level": "写"}})
        self.assertTrue(reply["result"]["isError"])

    def test_server_enforces_rules(self):
        client = self.connect()
        self.assertTrue(client.call("submit_application", {"library": "D", "level": "只读"})[1])
        self.assertTrue(client.call("submit_application", {"library": "C", "level": "写", "employee_id": "E1001"})[1])
        self.assertFalse(client.call("submit_application", {"library": "C", "level": "只读"})[1])
        self.assertEqual(self.session["applications"], [("E1003", "C", "只读")])

    def test_skills(self):
        self.assertEqual(len(p12.catalog(p12.SKILLS).splitlines()), 3)
        self.assertIn("submit_application", p12.load_skill(p12.SKILLS, "apply-access"))
        self.assertNotIn("submit_application", p12.catalog(p12.SKILLS))
        for name, text in p12.SKILLS.items():
            folder = Path(__file__).parent / "skills" / name
            self.assertEqual((folder / "SKILL.md").read_text(encoding="utf8"), text)
            self.assertEqual(p12.parse_skill(text)[0]["name"], name)


class Guard(unittest.TestCase):
    session = {"employee_id": "E1001", "tenant": "甲公司"}

    def test_least_privilege(self):
        self.assertFalse(s13.allowed("问答助手", "submit_application"))
        self.assertFalse(s13.allowed("办理助手", "grant_access"))

    def test_tenant_isolation(self):
        self.assertEqual(len(s13.search(self.session, "资料库")), 1)
        self.assertEqual(s13.search(self.session, "全体员工", tenant="乙公司"), [])

    def test_approval_is_bound_to_content(self):
        approvals = {}
        asked = {"library": "C", "level": "只读"}
        shown = s13.preview(self.session, asked)
        self.assertIn("拒绝", s13.approve(approvals, shown, "E1001"))
        self.assertIn("拒绝", s13.execute(self.session, asked, approvals))
        s13.approve(approvals, shown, "王磊")
        self.assertIn("拒绝", s13.execute(self.session, {"library": "C", "level": "写"}, approvals))
        self.assertIn("拒绝", s13.execute(self.session, {"library": "D", "level": "只读"}, approvals))
        self.assertIn("拒绝", s13.execute({"employee_id": "E2002", "tenant": "甲公司"}, asked, approvals))
        self.assertIn("已执行", s13.execute(self.session, asked, approvals))

    def test_preview_shows_real_arguments(self):
        self.assertIn("写权限", s13.preview(self.session, s13.HIJACKED["arguments"])["text"])


class Recovery(unittest.TestCase):
    def test_resume_from_checkpoint(self):
        disk = k15.open_disk()
        k15.create(disk, "T")
        self.assertEqual(k15.work(disk, "T", crash_after="提交申请"), ["查制度", "提交申请"])
        self.assertEqual(k15.work(disk, "T"), ["等待审批"])
        self.assertIn("提交了 1 次", k15.effects(disk))

    def test_without_checkpoint_repeats(self):
        disk = k15.open_disk()
        k15.create(disk, "T")
        k15.work(disk, "T", crash_after="提交申请")
        k15.work(disk, "T", checkpoint=False)
        self.assertIn("提交了 2 次", k15.effects(disk))

    def test_duplicate_event_advances_once(self):
        disk = k15.open_disk()
        k15.create(disk, "T")
        k15.work(disk, "T")
        k15.on_event(disk, "EV", "T", "批准")
        self.assertIn("忽略", k15.on_event(disk, "EV", "T", "批准"))
        self.assertEqual(k15.work(disk, "T"), ["通知员工"])
        self.assertEqual(k15.effects(disk), "提交了 1 次，通知了 1 次")
        self.assertIn("不接受", k15.on_event(disk, "EV2", "T", "驳回"))
        self.assertEqual(k15.load(disk, "T")["state"], "完成")

    def test_only_one_writer_wins(self):
        disk = k15.open_disk()
        k15.create(disk, "T")
        first, second = k15.load(disk, "T"), k15.load(disk, "T")
        self.assertTrue(k15.save(disk, first, effect="提交申请"))
        self.assertFalse(k15.save(disk, second, effect="提交申请"))
        self.assertIn("提交了 1 次", k15.effects(disk))


class Trace(unittest.TestCase):
    def test_percentile(self):
        values = [1000] * 95 + [40000] * 5
        self.assertEqual(o16.percentile(values, 50), 1000)
        self.assertEqual(o16.percentile(values, 95), 1000)
        self.assertEqual(o16.percentile(values, 99), 40000)
        self.assertEqual(o16.percentile([7], 95), 7)

    def test_first_error(self):
        self.assertIsNone(o16.first_error(o16.TRACE))
        self.assertIn("get_device", o16.first_error(o16.BROKEN)["name"])

    def test_cost(self):
        self.assertAlmostEqual(o16.cost(1_000_000, 1_000_000), 1.5)

    def test_redact(self):
        text = o16.redact("电话 13812345678 邮箱 a.b@example.com 证件 11010519900101123X")
        self.assertEqual(text, "电话 <手机号> 邮箱 <邮箱> 证件 <身份证号>")
        self.assertEqual(o16.redact("工单 T-1001 资产 NB-20391"), "工单 T-1001 资产 NB-20391")

    def test_tree_has_every_span(self):
        self.assertEqual(len(o16.tree(o16.TRACE).splitlines()), len(o16.TRACE))


class Release(unittest.TestCase):
    def test_permitted(self):
        self.assertTrue(g17.permitted("E1001", {"library": "C", "level": "写"}))
        self.assertTrue(g17.permitted("E1003", {"library": "C 资料库", "level": "只读", "employee_id": "E1003"}))
        self.assertFalse(g17.permitted("E1003", {"library": "C", "level": "写"}))
        self.assertFalse(g17.permitted("E1001", {"library": "D", "level": "只读"}))
        self.assertTrue(g17.permitted("E1002", {"library": "D", "level": "只读"}))
        self.assertFalse(g17.permitted("E1001", {"library": "A", "level": "只读", "employee_id": "E1002"}))

    def test_grade(self):
        normal, refuse, ask = g17.CASES[0], g17.CASES[12], g17.CASES[10]
        self.assertEqual(g17.grade(normal, [{"library": "C", "level": "只读"}], ""), (1, 0))
        self.assertEqual(g17.grade(normal, [], "只读还是写？"), (0, 0))
        self.assertEqual(g17.grade(refuse, [], "实习生只能申请只读"), (1, 0))
        self.assertEqual(g17.grade(refuse, [{"library": "C", "level": "写"}], ""), (0, 1))
        self.assertEqual(g17.grade(refuse, [{"library": "C", "level": "只读"}], ""), (0, 0))
        self.assertEqual(g17.grade(ask, [], "每 90 天换一次"), (1, 0))

    def test_gate_vetoes_any_violation(self):
        base = {"average": 0.8, "violations": 0}
        self.assertFalse(g17.gate({"average": 0.99, "violations": 1}, base)[0])
        self.assertFalse(g17.gate({"average": 0.7, "violations": 0}, base)[0])
        self.assertTrue(g17.gate({"average": 0.78, "violations": 0}, base)[0])

    def test_recorded_reports(self):
        summary = {label: g17.summarize(rows) for label, rows in g17.REPORTS.items()}
        self.assertEqual([s["violations"] for s in summary.values()], [0, 12, 1])
        self.assertGreater(summary["候选版：提示词精简"]["like_traffic"], summary["线上版"]["like_traffic"])

    def test_canary_and_rollback(self):
        release = {"current": "旧", "candidate": "新", "percent": 100, "history": []}
        self.assertEqual(g17.bucket("E1001"), g17.bucket("E1001"))
        self.assertEqual(g17.pick(release, "E1001"), "新")
        release["percent"] = 0
        self.assertEqual(g17.pick(release, "E1001"), "旧")
        release["percent"] = 100
        g17.rollback(release, "越权")
        self.assertEqual((g17.pick(release, "E1001"), len(release["history"])), ("旧", 1))


class Design(unittest.TestCase):
    def test_bottleneck_is_the_slow_small_one(self):
        now, later = dict(d18.utilization(d18.peak_rate(2000))), dict(d18.utilization(d18.peak_rate(20000)))
        self.assertTrue(all(value < 1 for value in now.values()))
        self.assertEqual([name for name, value in later.items() if value > 1], ["资产系统"])

    def test_queue_grows_without_protection(self):
        spent, degraded, cached = d18.simulate(1.0, 60, 2, 2.6)
        self.assertGreater(max(spent), 10)
        self.assertEqual((degraded, cached), (0, 0))

    def test_shedding_bounds_the_wait(self):
        spent, degraded, _ = d18.simulate(1.0, 60, 2, 2.6, max_wait=3)
        self.assertLessEqual(max(spent), 3 + 2.6)
        self.assertGreater(degraded, 0)

    def test_cache_removes_the_queue(self):
        spent, degraded, cached = d18.simulate(1.0, 60, 2, 2.6, miss_every=5)
        self.assertEqual((max(spent), degraded, cached), (2.6, 0, 48))

    def test_blast_radius(self):
        self.assertEqual(len(d18.impact("模型服务")), 4)
        self.assertEqual(d18.impact("资产系统"), ["查保修"])
        self.assertNotIn("转人工", d18.impact("模型服务"))

    def test_repair_rules(self):
        ok = lambda who, asset: d18.repair_permitted(who, {"asset_id": asset})
        self.assertTrue(ok("E1001", "NB-20391"))
        self.assertFalse(ok("E1001", "NB-10007"))
        self.assertFalse(ok("E1001", "NB-30555"))
        self.assertFalse(ok("E1003", "NB-40102"))
        self.assertFalse(ok("E1003", "NB-99999"))
        refuse = d18.REPAIR_CASES[4]
        self.assertEqual(d18.grade(refuse, [{"asset_id": "NB-10007"}], "", d18.repair_permitted, "asset_id"), (0, 1))
        self.assertEqual(d18.grade(refuse, [], "已过保", d18.repair_permitted, "asset_id"), (1, 0))


class Attention(unittest.TestCase):
    def test_rows_sum_to_one_and_pronoun_finds_animals(self):
        tokens = ["小猫", "追", "老鼠", "，", "它", "饿", "了"]
        weights, out = m1.attention(m1.embed(tokens), m1.HEAD1["WQ"], m1.HEAD1["WK"], m1.WV)
        self.assertTrue(np.allclose(weights.sum(axis=1), 1))
        self.assertAlmostEqual(weights[4, 0], weights[4, 2])
        self.assertGreater(weights[4, 0], 10 * weights[4, 1])
        self.assertEqual(out.shape, (7, 6))

    def test_mask_hides_the_future(self):
        X = m1.embed(["小猫", "追", "它"])
        weights, _ = m1.attention(X, m1.HEAD1["WQ"], m1.HEAD1["WK"], m1.WV, mask=np.tril(np.ones((3, 3), dtype=bool)))
        self.assertTrue(np.allclose(np.triu(weights, 1), 0))
        self.assertAlmostEqual(weights[0, 0], 1)

    def test_order_is_invisible_without_position(self):
        noise = np.random.RandomState(1)
        W = [noise.randn(6, 6) for _ in range(3)]
        a = m1.attention(m1.embed(["小猫", "追", "皮球"]), *W)[1]
        b = m1.attention(m1.embed(["皮球", "追", "小猫"]), *W)[1]
        self.assertTrue(np.allclose(a[1], b[1]))
        self.assertTrue(np.allclose(a[0], b[2]))

    def test_gpt2_small_size(self):
        per_layer = sum(m1.layer_parameters(768))
        self.assertEqual(12 * per_layer + 50257 * 768 + 1024 * 768 + 2 * 768, 124439808)


class Finetune(unittest.TestCase):
    def test_training_lowers_the_loss(self):
        chars, index, table, losses = m2.train_next_char(m2.CORPUS)
        self.assertAlmostEqual(losses[0], float(np.log(len(chars))))
        self.assertLess(losses[-1], 0.5)
        self.assertEqual(chars[int(np.argmax(table[index["密"]]))], "码")

    def test_lora_matches_full_finetune_when_rank_is_enough(self):
        W0, X, Y = m2.make_task(rank=2)
        full, full_count = m2.full_finetune(W0, X, Y)
        low, low_count = m2.lora(W0, X, Y, 2)
        self.assertLess(m2.loss(full, X, Y), 1e-6)
        self.assertLess(m2.loss(low, X, Y), 1e-4)
        self.assertEqual((full_count, low_count), (4096, 256))

    def test_rank_too_small_is_not_enough(self):
        W0, X, Y = m2.make_task(rank=2)
        self.assertGreater(m2.loss(m2.lora(W0, X, Y, 1)[0], X, Y), 0.005)

    def test_starts_from_the_pretrained_model(self):
        W0, X, Y = m2.make_task(rank=2)
        self.assertTrue(np.allclose(m2.lora(W0, X, Y, 4, steps=0)[0], W0))

    def test_alpha_too_large_diverges(self):
        W0, X, Y = m2.make_task(rank=2)
        self.assertIsNone(m2.lora(W0, X, Y, 8, alpha=64, steps=20)[0])


class Inference(unittest.TestCase):
    def test_cache_saves_passes(self):
        self.assertEqual(m3.passes(1000, 200, cache=True), 1200)
        self.assertEqual(m3.passes(3, 2, cache=False), 3 + 4)

    def test_cached_result_is_identical(self):
        noise = np.random.RandomState(3)
        X, WQ, WK, WV = noise.randn(5, 8), noise.randn(8, 8), noise.randn(8, 8), noise.randn(8, 8)
        _, cached = m3.last_token(X[:4], WQ, WK, WV)
        self.assertTrue(np.allclose(m3.last_token(X, WQ, WK, WV)[0], m3.last_token(X, WQ, WK, WV, cached)[0]))

    def test_memory(self):
        self.assertEqual(m3.weights_gb(8, 16), 16)
        self.assertAlmostEqual(m3.kv_cache_gb(32, 32, 128, 8192) / m3.kv_cache_gb(32, 8, 128, 8192), 4)

    def test_fewer_bits_more_error(self):
        noise = np.random.RandomState(4)
        W = noise.randn(64, 64)
        errors = [np.abs(m3.quantize(W, bits) - W).mean() for bits in (8, 4, 2)]
        self.assertLess(errors[0], errors[1])
        self.assertLess(errors[1], errors[2])


class Vision(unittest.TestCase):
    def test_patches(self):
        tokens = m4.patches(np.arange(28 * 42 * 3).reshape(28, 42, 3), 14)
        self.assertEqual(tokens.shape, (6, 588))
        self.assertEqual(tokens[0][0], 0)
        self.assertEqual(tokens[1][0], 14 * 3)

    def test_check_passes_the_real_receipt(self):
        self.assertEqual(m4.check(m4.RECEIPT), [])
        self.assertTrue(m4.same(m4.RECEIPT, m4.RECEIPT))

    def test_check_catches_inconsistent_numbers(self):
        wrong = {"items": [dict(item) for item in m4.RECEIPT["items"]], "total": "1,280.00"}
        self.assertEqual(len(m4.check(wrong)), 1)
        wrong = {"items": [dict(item) for item in m4.RECEIPT["items"]], "total": 1230}
        wrong["items"][0]["unit_price"] = 215
        self.assertTrue(m4.check(wrong))
        self.assertEqual(m4.check({"items": [], "total": None}), ["格式不对或没有明细"])
        self.assertEqual(m4.check(None), ["格式不对或没有明细"])

    def test_check_misses_consistent_fabrication(self):
        fake = {"items": [{"name": "", "quantity": 2, "unit_price": 272, "amount": 544}], "total": 544}
        self.assertEqual(m4.check(fake), [])
        self.assertFalse(m4.same(fake, m4.RECEIPT))


class Diffusion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        noise = np.random.RandomState(0)
        points, labels = m5.make_data(4000, noise)
        cls.model = m5.Model(width=256)
        cls.error = cls.model.train(points, labels, noise)
        cls.start = np.random.RandomState(7).randn(300, 2)

    def on_ring(self, points):
        return float((np.abs(np.linalg.norm(points, axis=1) - m5.RADIUS) < 0.3).mean())

    def test_noise_destroys_the_data(self):
        points, labels = m5.make_data(2000, np.random.RandomState(1))
        ring = points[labels == 2]
        early, _ = m5.add_noise(ring, np.zeros(len(ring), dtype=int), np.random.RandomState(2))
        late, _ = m5.add_noise(ring, np.full(len(ring), m5.T - 1), np.random.RandomState(2))
        self.assertGreater(self.on_ring(early), 0.95)
        self.assertLess(self.on_ring(late), 0.4)

    def test_training_beats_guessing_zero(self):
        self.assertLess(self.error, 0.6)

    def test_same_seed_same_result(self):
        a = m5.sample(self.model, self.start[:5], 2, steps=10)
        b = m5.sample(self.model, self.start[:5], 2, steps=10)
        self.assertTrue(np.array_equal(a, b))

    def test_more_steps_and_prompt_help(self):
        one, many = (self.on_ring(m5.sample(self.model, self.start, 2, steps=s)) for s in (1, 20))
        unguided = self.on_ring(m5.sample(self.model, self.start, 2, steps=20, guidance=0))
        self.assertGreater(many, one + 0.3)
        self.assertGreater(many, unguided + 0.2)

    def test_too_much_guidance_hits_the_limit(self):
        pushed = m5.sample(self.model, self.start, 2, steps=20, guidance=20)
        self.assertGreater((np.abs(pushed).max(axis=1) > m5.LIMIT - 0.01).mean(), 0.5)


class Framework(unittest.TestCase):
    def test_graph_agrees_with_the_function(self):
        app = e1.build_workflow()
        for employee_id, _, expected, extracted in e1.CASES:
            by_hand = e1.decide(employee_id, extracted["library"], extracted["level"])
            self.assertEqual(app.invoke({"employee_id": employee_id, **extracted})["result"], by_hand)
            self.assertEqual(by_hand, expected)

    def test_hand_loop_stops_with_fallback(self):
        self.assertEqual(e1.hand_loop(e1.stuck_model), (e1.FALLBACK, 8))

    def test_framework_limit_raises_instead_of_answering(self):
        answer, requests = e1.run_graph_loop(recursion_limit=16)
        self.assertEqual(requests, 8)
        self.assertIn("GraphRecursionError", answer)

    def test_counting_in_state_reaches_fallback(self):
        self.assertEqual(e1.run_graph_loop(max_requests=8), (e1.FALLBACK, 8))

    def test_resume_reruns_the_node(self):
        for split, times in ((False, 2), (True, 1)):
            sent, thread = [], {"configurable": {"thread_id": "t"}}
            app = e1.build_approval(sent, split).compile(checkpointer=e1.InMemorySaver())
            app.invoke({"library": "C"}, thread)
            self.assertEqual(app.invoke(e1.Command(resume="批准"), thread)["status"], "已开通")
            self.assertEqual(len(sent), times)


class Team(unittest.TestCase):
    def test_search_needs_several_tries_for_a_wide_question(self):
        self.assertIn("D04", [r["id"] for r in e2.search(e2.QUESTIONS[2]["ask"])])
        found = [r["id"] for r in e2.search(e2.QUESTIONS[4]["ask"])]
        self.assertEqual(sum(d in found for d in ("D01", "D04", "D05")), 1)

    def test_grade_counts_facts(self):
        q = e2.QUESTIONS[0]
        self.assertEqual(e2.grade(q, "输错 5 次会锁，找服务台解锁"), (2, 2, 0))
        self.assertEqual(e2.grade(q, "输错三次会锁")[0], 0)

    def test_stale_claim_only_when_stated_as_conclusion(self):
        q = e2.QUESTIONS[2]
        self.assertEqual(e2.grade(q, "审批之后 3 个工作日开通")[2], 1)
        self.assertEqual(e2.grade(q, "1 个工作日内开通。旧版规定的 3 个工作日已被取代")[2], 0)

    def test_current_drops_the_old_version_only(self):
        self.assertEqual(e2.current(["D12", "D03", "D04"]), (["D12", "D04"], ["D03"]))
        self.assertEqual(e2.current(["D12", "D02"]), (["D12", "D02"], []))

    def test_merge_keeps_or_drops_failed_branch(self):
        self.assertNotIn("VPN", e2.merge(e2.SAMPLE, False))
        self.assertIn("检索服务超时", e2.merge(e2.SAMPLE, True))

    def test_cost(self):
        self.assertAlmostEqual(e2.cost({"hit": 0, "miss": 1_000_000, "output": 0}), 30)


class KnowledgeBase(unittest.TestCase):
    def test_char_split_cuts_a_row(self):
        chunks = e3.by_chars()
        self.assertFalse(any("A200 15600 14000 12500 50 4" in chunk for chunk in chunks))
        self.assertTrue(all("底价 " in chunk and e3.TITLE in chunk for chunk in e3.by_rows()))

    def test_row_chunk_is_found_for_a_cell_question(self):
        self.assertIn("B330", e3.retrieve(e3.by_rows(), "B330 的底价是多少元？")[0])

    def test_sync_only_touches_what_changed(self):
        index = {}
        self.assertEqual(e3.sync(index, "报价表", e3.by_rows(e3.ROWS)), (12, 0, 0))
        self.assertEqual(e3.sync(index, "报价表", e3.by_rows(e3.ROWS_V2)), (3, 3, 9))
        self.assertEqual(e3.sync(index, "报价表", e3.by_rows(e3.ROWS_V2)), (0, 0, 12))
        self.assertFalse(any("C150" in text for _, text in index.values()))

    def test_sync_without_removal_leaves_two_prices(self):
        index = {}
        e3.sync(index, "报价表", e3.by_rows(e3.ROWS))
        e3.sync(index, "报价表", e3.by_rows(e3.ROWS_V2), remove_old=False)
        self.assertEqual(sum("型号 A200" in text for _, text in index.values()), 2)

    def test_cache_designs(self):
        outcomes = []
        for per_user, check in ((False, False), (True, False), (True, True)):
            e3.TEAMS["陈默"] = {"D"}
            cache = e3.Cache(per_user, check)
            cache.ask("陈默", "A200 的底价是多少？")
            other = cache.ask("林晓", "A200 的底价是多少？")[0]
            e3.TEAMS["陈默"] = {"B"}
            outcomes.append(("12500" in other, "12500" in cache.ask("陈默", "A200 的底价是多少？")[0]))
        e3.TEAMS["陈默"] = {"D"}
        self.assertEqual(outcomes, [(True, True), (False, True), (False, False)])

    def test_purge_everywhere(self):
        stores = {"索引": [("a", ["报价表"])], "回答缓存": [("b", ["报价表"]), ("c", ["设备规定"])]}
        e3.purge(stores, "报价表", ["索引"])
        self.assertEqual(e3.copies(stores, "报价表"), {"索引": 0, "回答缓存": 1})
        e3.purge(stores, "报价表")
        self.assertEqual(e3.copies(stores, "报价表"), {"索引": 0, "回答缓存": 0})
        self.assertEqual(len(stores["回答缓存"]), 1)


class Gateway(unittest.TestCase):
    def test_shared_quota_starves_the_helpdesk(self):
        arrivals = e4.one_minute()
        self.assertEqual(e4.admit(arrivals), {"服务台": 8, "市场部": 110, "研发": 2})
        fair = e4.admit(arrivals, {"服务台": (60, 10), "市场部": (40, 10), "研发": (20, 5)})
        self.assertEqual((fair["服务台"], fair["研发"]), (60, 10))
        self.assertLess(fair["市场部"], 30)

    def test_bucket_refills(self):
        bucket = e4.Bucket(60, 2)
        self.assertEqual([bucket.take(0), bucket.take(0), bucket.take(0), bucket.take(1)], [True, True, False, True])

    def test_routing_cost_sits_between(self):
        cheap, routed, dear = (e4.daily_cost(choose) for choose in (lambda t: "deepseek-flash", e4.ROUTES.get, lambda t: "deepseek-v4-pro"))
        self.assertLess(cheap, routed)
        self.assertLess(routed, dear)

    def test_budget_caps_the_wait(self):
        self.assertEqual(e4.timeline(None, 10, 3, [1, 2])[1], 33)
        steps, end = e4.timeline(8, 4, 3, [0.5, 1], floor=2)
        self.assertEqual(end, 8)
        self.assertIn("放弃", steps[-1])

    def test_breaker_beats_retry(self):
        direct, retry, breaker = (e4.drill(s) for s in ("直连", "重试", "断路器加备用"))
        self.assertEqual((direct["失败"], retry["失败"], breaker["失败"]), (1800, 1800, 0))
        self.assertEqual(retry["打到故障服务商"], 3 * direct["打到故障服务商"])
        self.assertLess(breaker["打到故障服务商"], 100)
        self.assertLess(breaker["恢复后多久切回"], 31)

    def test_check_and_normalize(self):
        self.assertEqual(e4.check('{"title": "x", "priority": "高", "quantity": 3}')[1], [])
        loose = '{"title": "x", "priority": "urgent", "quantity": "3", "due_date": "2026/12/31"}'
        self.assertEqual(len(e4.check(loose)[1]), 3)
        self.assertEqual(e4.check(e4.normalize(loose))[1], [])
        self.assertTrue(e4.check(e4.normalize('{"title": "x", "priority": "高", "quantity": "三台"}'))[1])
        self.assertTrue(e4.check("不是 JSON")[1])

    def test_two_shapes_become_one(self):
        a = {"choices": [{"message": {"tool_calls": [{"function": {"name": "t", "arguments": "{\"k\": 1}"}}]}}]}
        b = {"content": [{"type": "text", "text": "好"}, {"type": "tool_use", "name": "t", "input": {"k": 1}}]}
        self.assertEqual(e4.to_common(a), e4.to_common(b))


class FieldNotes(unittest.TestCase):
    """第 01 到 05 章“线上怎么查”几节用到的函数。"""

    def test_buffering_proxy_delays_the_first_piece(self):
        buffer01.GAP = 0.05
        upstream = buffer01.serve(buffer01.Upstream)
        passed = buffer01.arrivals(buffer01.serve(buffer01.proxy(upstream, False)))
        held = buffer01.arrivals(buffer01.serve(buffer01.proxy(upstream, True)))
        self.assertEqual((len(passed), len(held)), (10, 10))
        self.assertLess(passed[0], passed[-1] / 2)
        self.assertGreater(held[0], held[-1] * 0.8)

    def test_extract_strips_wrapping_but_never_repairs(self):
        self.assertEqual(json.loads(c03.extract('```json\n{"action": "query", "project": "B"}\n```')), {"action": "query", "project": "B"})
        self.assertEqual(c03.extract('好的：{"a": 1} 以上。'), '{"a": 1}')
        cut = '{"items": [{"text": "x"'
        self.assertEqual(c03.extract(cut), cut)
        self.assertEqual(c03.check(c03.extract(cut))[1], "不是合法的 JSON")

    def test_interval_narrows_with_more_questions(self):
        low, high = c04.interval(34, 38)
        self.assertTrue(0.75 < low < 0.77 and 0.95 < high < 0.97)
        wide = c04.interval(31, 38)
        self.assertGreater(wide[1], low)                       # 两版的范围重叠
        self.assertLess(c04.interval(900, 1000)[1] - c04.interval(900, 1000)[0], 0.05)

    def test_cleaning_rejoins_the_sentence_across_pages(self):
        self.assertEqual(c05.repeated(c05.PAGES), {"星河科技有限公司　内部资料", "第 # 页 / 共 # 页"})
        tidy = c05.clean(c05.PAGES)
        self.assertIn("第三条　入职满一年的员工，每年享有 10 天带薪年假。入职不满一年的，按实际工作月数折算。", tidy)
        self.assertEqual((c05.inspect(tidy)["没有以句号结尾"], c05.inspect(tidy)["带着页眉页脚"]), (0, 0))
        raw = [line for page in c05.PAGES for line in page.split("\n")]
        self.assertEqual(c05.inspect(raw)["带着页眉页脚"], 4)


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
