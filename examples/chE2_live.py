"""同一批问题，分别交给一个 Agent 和一组 Agent（规划、检索员、核对员、汇总），比结果、请求次数、token、耗时和费用。

有密钥：调用模型，并把原始响应存进 recE2.json。
没密钥：读 recE2.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from chE2 import DOCS, QUESTIONS, RULE, cost, grade, merge, read, search

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("recE2.json")
ROUNDS = 3

if KEY:          # 已经录过的任务不重录，只补新的。想整份重录，先删掉 recE2.json
    tape = json.loads(RECORD.read_text(encoding="utf8")) if RECORD.exists() else {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 recE2.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


class Run:
    """一个 Agent 的一次工作。每次模型响应和耗时按名字存进录制文件，回放时原样取出。"""

    def __init__(self, name):
        self.name, self.started, self.cursor = name, time.time(), 0
        self.live = bool(KEY) and name not in tape["runs"]
        self.saved = tape["runs"].setdefault(name, {"replies": [], "seconds": 0})

    def chat(self, messages, **options):
        if not self.live:
            self.cursor += 1
            return self.saved["replies"][self.cursor - 1]
        body = {"model": MODEL, "messages": messages, "max_tokens": 700, **options}
        if "deepseek" in BASE:
            body["thinking"] = {"type": "disabled"}
        request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                         headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    reply = json.load(response)
                break
            except urllib.error.HTTPError as error:
                if error.code not in (429, 500, 502, 503) or attempt == 2:
                    sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
                time.sleep(3 * (attempt + 1))
        self.saved["replies"].append(reply)
        return reply

    def done(self):
        if self.live:
            self.saved["seconds"] = round(time.time() - self.started, 2)
        usage = [reply["usage"] for reply in self.saved["replies"]]
        hit = sum(u.get("prompt_cache_hit_tokens", 0) for u in usage)
        return {"requests": len(usage), "seconds": self.saved["seconds"], "hit": hit,
                "miss": sum(u["prompt_tokens"] for u in usage) - hit, "output": sum(u["completion_tokens"] for u in usage)}


def function(name, description, properties, required):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required}}}


TOOLS = [function("search_docs", "按关键词搜索 IT 制度和问答，返回最相关的 3 份的编号、标题、性质、生效日期和开头", {"query": {"type": "string"}}, ["query"]),
         function("read_doc", "按编号读一份资料的全文", {"id": {"type": "string"}}, ["id"])]


STOP = "停止调用工具。按已经查到的内容，现在就给出最后的输出。"


def loop(run, system, ask, max_requests, stop=False):
    """第 09 章的循环：模型要查就替它查，不要工具了就返回它的回答。
    到了上限：stop=False 返回 None；stop=True 再请求一次，不给工具，让它按已经查到的收尾。"""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": ask}]
    for _ in range(max_requests):
        message = run.chat(messages, tools=TOOLS)["choices"][0]["message"]
        messages.append({key: message[key] for key in ("role", "content", "tool_calls") if message.get(key) is not None})
        if not message.get("tool_calls"):
            return message.get("content") or ""
        for call in message["tool_calls"]:
            arguments = json.loads(call["function"]["arguments"] or "{}")
            result = search(arguments.get("query", "")) if call["function"]["name"] == "search_docs" else read(arguments.get("id", ""))
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, ensure_ascii=False)})
    if not stop:
        return None
    messages.append({"role": "user", "content": STOP})
    return run.chat(messages)["choices"][0]["message"].get("content") or ""


def add(*usages):
    return {field: round(sum(usage[field] for usage in usages), 2) for field in ("requests", "seconds", "hit", "miss", "output")}


SINGLE = f"""你是公司 IT 服务台的助手。用工具查资料，再回答员工的问题。只按查到的资料回答，没查到的如实说。
{RULE}
回答要简短，逐项写清楚做什么、找谁、多久。"""


def single(name, ask):
    run = Run(name)
    answer = loop(run, SINGLE, ask, 8)
    return {"answer": answer or "（步数用完，没有给出回答）", **run.done()}


PLAN = """你是规划员。把员工的问题拆成 1 到 4 个可以分头去查资料的子问题，每个子问题要自己就能看懂。问题本身很简单就只给 1 个。
只输出一个 JSON 对象：{"subtasks": ["子问题", ...]}"""
WORKER = """你是检索员，只负责查清下面这一个子问题。用工具查资料，查到几种不同的说法就都列出来，不要自己取舍。
查完只输出一个 JSON 对象：{"findings": [{"topic": "简短的话题", "claim": "资料里的说法，带上数字和找谁", "source": "资料编号"}], "missing": "没查到的部分，没有就留空"}"""
CHECK = f"""你是核对员。下面是几位检索员查到的说法，每条带着资料的性质和生效日期。找出互相矛盾的说法并裁决。
{RULE}
只输出一个 JSON 对象：{{"verified": [{{"topic": "话题", "claim": "采用的说法", "source": "资料编号"}}], "conflicts": [{{"topic": "话题", "chosen": "采用的资料编号", "dropped": ["没采用的资料编号"], "why": "一句话"}}]}}"""
WORKER2 = WORKER.replace("查到几种不同的说法", "一般搜一两次、读一两份相关的资料就够了，能回答这个子问题就停。查到几种不同的说法")
SUM = "你是公司 IT 服务台的助手。只根据下面核对过的说法回答员工的问题，不要补充里面没有的内容；标着没有查到的部分要如实说。回答要简短，逐项写清楚做什么、找谁、多久。"


def worker(name, task, improved):
    """一个检索员。结果解析不出来、或者步数用完，都算这个分支失败，把原因留下。
    improved=True：提示词里说了什么时候该停；到了上限也不白查，让它按已查到的交卷。"""
    run = Run(name)
    content = loop(run, WORKER2 if improved else WORKER, task, 5, stop=improved)
    branch = {"task": task, "ok": False, "findings": [], "error": "步数用完", "usage": None}
    if content is not None:
        found = re.search(r"\{.*\}", content, re.S)
        try:
            data = json.loads(found.group(0))
            branch.update(ok=bool(data.get("findings")), findings=data.get("findings") or [], error=data.get("missing") or "没有查到相关资料")
        except (AttributeError, ValueError):
            branch["error"] = "输出不是合法的 JSON"
    branch["usage"] = run.done()
    return branch


def describe(finding):
    doc = DOCS.get(finding.get("source"), {})
    return f"{finding.get('topic')}：{finding.get('claim')}（{finding.get('source')}，{doc.get('kind', '未知')}，{doc.get('date', '未知')} 生效）"


def team(name, ask, improved=False):
    """规划 → 几个检索员同时查 → 核对 → 汇总。耗时按实际经过的时间算：检索员是并行的，只算最慢的那个。"""
    run = Run(name + "/规划")
    reply = run.chat([{"role": "system", "content": PLAN}, {"role": "user", "content": ask}], temperature=0, response_format={"type": "json_object"})
    subtasks = (json.loads(reply["choices"][0]["message"]["content"]).get("subtasks") or [ask])[:4]
    plan = run.done()
    with ThreadPoolExecutor(4 if KEY else 1) as pool:
        branches = list(pool.map(lambda pair: worker(f"{name}/检索{pair[0]}", pair[1], improved), enumerate(subtasks)))
    lines = [describe(finding) for branch in branches for finding in branch["findings"]]
    lines += [f"【没有查到】{branch['task']}：{branch['error']}" for branch in branches if not branch["ok"]]
    run = Run(name + "/核对")
    reply = run.chat([{"role": "system", "content": CHECK}, {"role": "user", "content": "\n".join(lines)}], temperature=0, response_format={"type": "json_object"}, max_tokens=1200)
    try:
        checked = json.loads(reply["choices"][0]["message"]["content"])
    except ValueError:
        checked = {"verified": [finding for branch in branches for finding in branch["findings"]], "conflicts": []}
    check = run.done()
    run = Run(name + "/汇总")
    verified = "\n".join(describe(finding) for finding in checked.get("verified") or [])
    failed = "\n".join(f"【没有查到】{branch['task']}" for branch in branches if not branch["ok"])
    reply = run.chat([{"role": "system", "content": SUM}, {"role": "user", "content": f"员工的问题：{ask}\n\n核对过的说法：\n{verified}\n{failed}"}], temperature=0)
    summary = run.done()
    total = add(plan, check, summary, *[branch["usage"] for branch in branches])
    total["seconds"] = round(plan["seconds"] + max(branch["usage"]["seconds"] for branch in branches) + check["seconds"] + summary["seconds"], 2)
    return {"answer": reply["choices"][0]["message"]["content"], "subtasks": len(subtasks), "branches": branches,
            "conflicts": checked.get("conflicts") or [], "failed": sum(not branch["ok"] for branch in branches), **total}


KINDS = {"单个": "单个 Agent", "一组": "一组 Agent", "一组改": "一组 Agent，改过检索员"}
jobs = [(kind, number, round_number) for kind in KINDS for number in range(len(QUESTIONS)) for round_number in range(ROUNDS)]


def do(job):
    kind, number, round_number = job
    name, ask = f"{kind}/{number}/{round_number}", QUESTIONS[number]["ask"]
    return single(name, ask) if kind == "单个" else team(name, ask, improved=kind == "一组改")


with ThreadPoolExecutor(3 if KEY else 1) as pool:
    outcomes = dict(zip(jobs, pool.map(do, jobs)))

print(f"8 个问题，每个问 {ROUNDS} 遍。窄问题 4 个（答案在一两份资料里），宽问题 4 个（要查三份以上）")
print("说对的事实　过期结论　请求次数　输入 token　输出 token　耗时　　　费用（美分）　做法")
summary = {}
for scope in ("窄", "宽"):
    for kind in KINDS:
        rows = [(outcomes[job], QUESTIONS[job[1]]) for job in jobs if job[0] == kind and QUESTIONS[job[1]]["id"].startswith(scope)]
        grades = [grade(question, outcome["answer"]) for outcome, question in rows]
        mean = lambda field: sum(outcome[field] for outcome, _ in rows) / len(rows)
        hit, total, stale = (sum(g[i] for g in grades) for i in range(3))
        spend = sum(cost(outcome) for outcome, _ in rows) / len(rows)
        summary[scope + kind] = {"hit": hit, "total": total, "stale": stale, "requests": round(mean("requests"), 1), "input": round(mean("hit") + mean("miss")),
                                 "output": round(mean("output")), "seconds": round(mean("seconds"), 1), "cents": round(spend, 4)}
        print(f"{hit:>3} / {total:<3}　　　{stale:>2} 处　　{mean('requests'):>5.1f}　　{mean('hit') + mean('miss'):>8.0f}　　{mean('output'):>7.0f}　　{mean('seconds'):>5.1f} 秒　{spend:>8.4f}　　　{scope}问题，{KINDS[kind]}")

print("\n逐题看（3 遍合计：说对的事实 / 应有的事实，括号里是把过期说法当结论的处数）")
per_question = []
for number, question in enumerate(QUESTIONS):
    cells = []
    for kind in KINDS:
        grades = [grade(question, outcomes[(kind, number, r)]["answer"]) for r in range(ROUNDS)]
        cells.append((sum(g[0] for g in grades), sum(g[1] for g in grades), sum(g[2] for g in grades)))
    per_question.append(cells)
    print(f"{question['id']}　单个 {cells[0][0]:>2}/{cells[0][1]:<2}（{cells[0][2]}）　一组 {cells[1][0]:>2}/{cells[1][1]:<2}（{cells[1][2]}）　改过 {cells[2][0]:>2}/{cells[2][1]:<2}（{cells[2][2]}）　｜{question['ask'][:30]}")

print("\n检索分支的去向")
branch_rows = {}
for kind in ("一组", "一组改"):
    teams = [outcomes[job] for job in jobs if job[0] == kind]
    branches = [branch for team_run in teams for branch in team_run["branches"]]
    failed = [branch for branch in branches if not branch["ok"]]
    full = sum(branch["usage"]["requests"] >= 5 for branch in branches)
    branch_rows[kind] = {"branches": len(branches), "failed": len(failed), "full": full, "conflicts": sum(len(team_run["conflicts"]) for team_run in teams)}
    print(f"{KINDS[kind]}：24 次任务派出 {len(branches)} 个检索分支，失败 {len(failed)} 个，其中查满 5 次还没交卷的 {sum(branch['error'] == '步数用完' for branch in failed)} 个；核对员报告矛盾 {branch_rows[kind]['conflicts']} 处")
spent = lambda rows: sum(cost(row) for row in rows)
first_team = [outcomes[job] for job in jobs if job[0] == "一组"]
lost = spent([branch["usage"] for team_run in first_team for branch in team_run["branches"] if not branch["ok"]])
branch_rows["lost_share"] = round(lost / spent(first_team), 2)
print(f"第一版里，失败分支花掉的钱占一组 Agent 全部费用的 {lost / spent(first_team):.0%}")
wasted = next(branch for job in jobs if job[0] == "一组" for branch in outcomes[job]["branches"] if branch["error"] == "步数用完")
print(f"一个查满 5 次的分支：“{wasted['task'][:40]}”")
for reply in tape["runs"][next(name for name, saved in tape["runs"].items() if name.startswith("一组/") and "/检索" in name and len(saved["replies"]) == 5 and saved["replies"][-1]["choices"][0]["message"].get("tool_calls"))]["replies"]:
    calls = reply["choices"][0]["message"].get("tool_calls") or []
    print("　" + "；".join(f"{'搜' if call['function']['name'] == 'search_docs' else '读'} {list(json.loads(call['function']['arguments']).values())[0]}" for call in calls))
example = outcomes[("一组改", 2, 0)]
print(f"\n改过之后的一次：“{QUESTIONS[2]['ask']}”")
for branch in example["branches"]:
    for finding in branch["findings"]:
        print("　检索员：" + describe(finding))
for conflict in example["conflicts"]:
    print(f"　核对员：采用 {conflict.get('chosen')}，没采用 {conflict.get('dropped')}。{conflict.get('why')}")

# 实验二：矛盾的资料直接交给模型，带不带“性质和生效日期”和裁决规则
CLASH = [("现在申请 VPN，批了之后多久能开通？", ["D12", "D03", "D04"], r"1\s*个工作日", r"3\s*个工作日"),
         ("笔记本电脑用满几年可以申请换新？", ["D12", "D02"], r"4\s*年", r"3\s*年"),
         ("实习生能申请 VPN 吗？", ["D13", "D03", "D04"], r"可以|能申请|双重审批", r"不[能得]申请|不可以|不能")]
TIMES = 5
print(f"\n实验二　把互相矛盾的几份资料直接交给模型回答，每种给法问 {TIMES} 遍")
clash_rows = []
for number, (ask, sources, right, wrong) in enumerate(CLASH):
    counts = []
    for label, with_meta in (("只给正文", False), ("带性质、日期和规则", True)):
        good = bad = 0
        for n in range(TIMES):
            run = Run(f"矛盾/{number}/{label}/{n}")
            material = "\n".join((f"[{DOCS[s]['title']}｜{DOCS[s]['kind']}｜{DOCS[s]['date']} 生效] " if with_meta else "") + DOCS[s]["text"] for s in sources)
            system = "你是公司 IT 服务台的助手。只根据下面的资料，用一句话回答员工的问题，给出一个明确的结论。" + (RULE if with_meta else "")
            answer = run.chat([{"role": "system", "content": system}, {"role": "user", "content": f"资料：\n{material}\n\n问题：{ask}"}], max_tokens=200)["choices"][0]["message"]["content"]
            run.done()
            first = answer.strip().split("。")[0]
            good += bool(re.search(right, first)) and not re.search(wrong, first)
            bad += bool(re.search(wrong, first)) and not re.search(right, first)
        counts.append((good, bad))
    clash_rows.append(counts)
    print(f"只给正文：答新规 {counts[0][0]}、答旧说法 {counts[0][1]}、两头都提 {TIMES - sum(counts[0])}　　带性质、日期和规则：答新规 {counts[1][0]}、答旧说法 {counts[1][1]}、两头都提 {TIMES - sum(counts[1])}　｜{ask}")

# 实验三：有一个检索分支失败了。把它丢掉，还是留一条记录
number = 4
source = outcomes[("一组改", number, 0)]["branches"]
target = next(i for i, branch in enumerate(source) if "VPN" in branch["task"])
branches = [{"task": branch["task"], "ok": i != target, "error": "检索服务超时",
             "found": "；".join(describe(finding) for finding in branch["findings"])} for i, branch in enumerate(source)]
print(f"\n实验三　“{QUESTIONS[number]['ask'][:14]}……”里，让查 VPN 的那个检索分支超时，再交给汇总，每种做法 3 遍")
broken_rows = []
for label, keep in (("丢掉失败的分支", False), ("留下失败的记录", True)):
    reason = invents = 0
    for n in range(3):
        run = Run(f"失败分支/{number}/{label}/{n}")
        answer = run.chat([{"role": "system", "content": SUM}, {"role": "user", "content": f"员工的问题：{QUESTIONS[number]['ask']}\n\n核对过的说法：\n{merge(branches, keep)}"}], temperature=0)["choices"][0]["message"]["content"]
        run.done()
        about = " ".join(" ".join(part for part in re.split(r"\n\s*\n|\n(?=\*\*\d)", answer) if "VPN" in part).split())
        reason += "超时" in about
        invents += bool(re.search(r"安全培训|1\s*个工作日", about))
        if n == 0:
            sample = about
    broken_rows.append((reason, invents, sample))
    print(f"{label}：编出 VPN 办法的 {invents} / 3，说出“是检索超时”的 {reason} / 3")
    print(f"　它关于 VPN 的那一段：{sample[:120]}")

if KEY:
    tape["summary"] = summary
    tape["per_question"] = per_question
    tape["branch_rows"] = branch_rows
    tape["clash_rows"] = clash_rows
    tape["example"] = [[finding for finding in branch["findings"]] for branch in example["branches"]]
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {sum(len(run['replies']) for run in tape['runs'].values())} 次响应存进 {RECORD.name}")
