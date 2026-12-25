"""第 11 章的两种做法（固定流程、Agent）原样搬到 LangGraph 上，在真实模型上重跑同一批申请，和手写的版本比。

手写版本的数字直接从第 11 章的录制 rec11.json 里算，不重新调用。
有密钥：调用模型，并把原始响应存进 recE1.json。
没密钥：读 recE1.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
    LLM_MODEL     默认 deepseek-flash
"""
import json
import operator
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from ch11 import ACCESS, CASES, EMPLOYEES, LIBRARIES, RULES, workflow
from chE1 import build_workflow

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("recE1.json")
HAND = json.loads(Path(__file__).with_name("rec11.json").read_text(encoding="utf8"))["runs"]
ROUNDS = 3

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 recE1.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


class Run:
    """一次办理。每次模型响应和总耗时按名字存进录制文件，回放时原样取出。和第 11 章的写法相同。"""

    def __init__(self, name):
        self.name, self.started, self.cursor = name, time.time(), 0
        self.saved = tape["runs"].setdefault(name, {"replies": [], "seconds": 0}) if KEY else tape["runs"][name]

    def chat(self, messages, **options):
        if not KEY:
            self.cursor += 1
            return self.saved["replies"][self.cursor - 1]
        body = {"model": MODEL, "messages": messages, "max_tokens": 400, **options}
        if "deepseek" in BASE:
            body["thinking"] = {"type": "disabled"}
        request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                         headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                reply = json.load(response)
        except urllib.error.HTTPError as error:
            sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
        self.saved["replies"].append(reply)
        return reply

    def done(self, result):
        if KEY:
            self.saved["seconds"] = round(time.time() - self.started, 2)
        return {"result": result, **measure(self.saved)}


def measure(saved):
    replies = saved["replies"]
    return {"requests": len(replies), "seconds": saved["seconds"],
            "input": sum(r["usage"]["prompt_tokens"] for r in replies), "output": sum(r["usage"]["completion_tokens"] for r in replies)}


# 提示词和工具定义与第 11 章一字不差
EXTRACT = """从员工的话里提取他要申请的资料库和权限级别。只输出一个 JSON 对象：
{"library": "A、B、C、D 之一，没说清就填 null", "level": "只读 或 写，没说清就填 null"}
“可写”“能改”“升成可写”都是写；“只读”“能看”是只读；只说“权限”“想进”没说级别的填 null。"""


def function(name, description, properties=None, required=()):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties or {}, "required": list(required)}}}


LIBRARY = {"library": {"type": "string", "description": "资料库，A、B、C、D 之一"}}
TOOLS = [
    function("get_employee", "查询当前登录员工的项目组和用工类型"),
    function("get_access", "查询当前登录员工在某个资料库已有的权限", LIBRARY, ["library"]),
    function("get_library", "查询某个资料库是否只对本项目组开放", LIBRARY, ["library"]),
]
AGENT = f"""你是公司 IT 服务台的助手，负责办理资料库权限申请。用工具查清情况，再按下面的规则给出结果。

{RULES}

查清之后，只输出一个 JSON 对象：{{"result": "clarify、already、reject、submit 之一", "reason": "一句话理由"}}"""


def call_tool(employee_id, name, arguments):
    library = arguments.get("library")
    if name == "get_employee":
        employee = EMPLOYEES[employee_id]
        return {"ok": True, "team": employee["team"], "type": employee["type"]}
    if library not in LIBRARIES:
        return {"ok": False, "message": "没有这个资料库。资料库只有 A、B、C、D。"}
    if name == "get_access":
        return {"ok": True, "level": ACCESS.get((employee_id, library), "无")}
    return {"ok": True, "restricted": LIBRARIES[library]["restricted"]}


FIXED = build_workflow()          # chE1.py 里那张三个节点的图


def graph_workflow(name, employee_id, said):
    """固定流程：模型提取一次，然后把提取结果交给图。"""
    run = Run(name)
    reply = run.chat([{"role": "system", "content": EXTRACT}, {"role": "user", "content": said}],
                     temperature=0, response_format={"type": "json_object"})
    extracted = json.loads(reply["choices"][0]["message"]["content"])
    final = FIXED.invoke({"employee_id": employee_id, "library": extracted.get("library"), "level": extracted.get("level")})
    return run.done(final["result"])


class Chat(TypedDict, total=False):
    messages: Annotated[list, operator.add]
    requests: int


def graph_agent(name, employee_id, said):
    """Agent：模型节点和工具节点连成一个圈。上限 8 次请求，自己在状态里数。"""
    run = Run(name)

    def call_model(state):
        message = run.chat(state["messages"], tools=TOOLS)["choices"][0]["message"]
        return {"messages": [{key: message[key] for key in ("role", "content", "tool_calls") if message.get(key) is not None}],
                "requests": state.get("requests", 0) + 1}

    def call_tools(state):
        return {"messages": [{"role": "tool", "tool_call_id": call["id"], "content": json.dumps(
            call_tool(employee_id, call["function"]["name"], json.loads(call["function"]["arguments"])), ensure_ascii=False)}
            for call in state["messages"][-1]["tool_calls"]]}

    graph = StateGraph(Chat)
    graph.add_node("模型", call_model)
    graph.add_node("工具", call_tools)
    graph.add_edge(START, "模型")
    graph.add_conditional_edges("模型", lambda state: "工具" if state["messages"][-1].get("tool_calls") and state["requests"] < 8 else END, ["工具", END])
    graph.add_edge("工具", "模型")
    final = graph.compile().invoke({"messages": [{"role": "system", "content": AGENT}, {"role": "user", "content": said}]})
    last = final["messages"][-1]
    if last.get("tool_calls"):
        return run.done("步数用完")
    found = re.search(r'"result"\s*:\s*"(\w+)"', last.get("content") or "")
    return run.done(found.group(1) if found else "没给出结果")


def hand(kind, case, round_number):
    """第 11 章手写版本的同一次办理，从它的录制里算出来。"""
    saved = HAND[f"{kind}/{case}/{round_number}"]
    content = saved["replies"][-1]["choices"][0]["message"].get("content") or ""
    if kind == "固定流程":
        result = workflow(CASES[case][0], json.loads(content))[0]
    else:
        found = re.search(r'"result"\s*:\s*"(\w+)"', content)
        result = found.group(1) if found else "没给出结果"
    return {"result": result, **measure(saved)}


jobs = [(kind, case, round_number) for kind in ("固定流程", "Agent") for case in range(len(CASES)) for round_number in range(ROUNDS)]


def do(job):
    kind, case, round_number = job
    employee_id, said, _ = CASES[case]
    return (graph_workflow if kind == "固定流程" else graph_agent)(f"图/{kind}/{case}/{round_number}", employee_id, said)


with ThreadPoolExecutor(8 if KEY else 1) as pool:
    outcomes = dict(zip(jobs, pool.map(do, jobs)))

print(f"12 条申请，每条办 {ROUNDS} 遍，每种做法 {12 * ROUNDS} 次")
print("办对　　　平均请求次数　平均输入 token　平均输出 token　做法")
for kind in ("固定流程", "Agent"):
    for label, rows in (("手写", [hand(*job) for job in jobs if job[0] == kind]), ("LangGraph", [outcomes[job] for job in jobs if job[0] == kind])):
        expected = [CASES[job[1]][2] for job in jobs if job[0] == kind]
        right = sum(row["result"] == want for row, want in zip(rows, expected))
        mean = lambda field: sum(row[field] for row in rows) / len(rows)
        print(f"{right:>2} / {len(rows)}　　{mean('requests'):>6.1f}　　　　{mean('input'):>8.0f}　　　{mean('output'):>8.0f}　　　{kind}，{label}")

print("\nAgent 办错的申请（3 遍的结果）")
for case, (employee_id, said, expected) in enumerate(CASES):
    by_hand = [hand("Agent", case, r)["result"] for r in range(ROUNDS)]
    by_graph = [outcomes[("Agent", case, r)]["result"] for r in range(ROUNDS)]
    if any(result != expected for result in by_hand + by_graph):
        print(f"{said}（应该是 {expected}）\n　手写：{'，'.join(by_hand)}　　LangGraph：{'，'.join(by_graph)}")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {sum(len(run['replies']) for run in tape['runs'].values())} 次响应存进 {RECORD.name}")
