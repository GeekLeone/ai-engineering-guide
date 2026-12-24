"""在真实模型上跑第 09 章的循环。

有密钥：调用模型，并把原始响应存进 rec09.json。
没密钥：读 rec09.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com ，换成任何兼容 OpenAI 接口的服务都行。
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

from ch09 import TOOLS, run

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec09.json")

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "calls": []}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec09.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")
position = 0


def function(name, description, properties=None, required=()):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties or {}, "required": list(required)}}}


SCHEMAS = [
    function("list_my_tickets", "列出当前登录员工本人提交的工单"),
    function("get_ticket", "按工单号查询一张工单的详情", {"ticket_id": {"type": "string", "description": "工单号，例如 T-1042"}}, ["ticket_id"]),
    function("search_policy", "在公司制度库里检索。回答任何关于公司规定的问题之前，先调用它。", {"query": {"type": "string", "description": "检索词"}}, ["query"]),
]


def model():
    """返回一个 decide 函数和它的账本。每跑一个任务用一个新的。"""
    usage = []

    def decide(messages, allow_tools):
        global position
        body = {"model": MODEL, "messages": messages, "max_tokens": 600}
        if allow_tools:
            body["tools"] = SCHEMAS
        if "deepseek" in BASE:
            body["thinking"] = {"type": "disabled"}
        if KEY:
            request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                             headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
            try:
                with urllib.request.urlopen(request, timeout=120) as response:
                    reply = json.load(response)
            except urllib.error.HTTPError as error:
                sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
            tape["calls"].append(reply)
        else:
            reply = tape["calls"][position]
            position += 1
        usage.append((reply["usage"]["prompt_tokens"], reply["usage"]["completion_tokens"]))
        message = reply["choices"][0]["message"]
        return {key: message[key] for key in ("role", "content", "tool_calls") if message.get(key) is not None}
    return decide, usage


def brief(text, limit=150):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit] + "……"


SESSION = {"employee_id": "E1001", "name": "林晓"}
LOOSE = {"max_requests": 15, "patience": 99}            # 相当于不设防，只留一个很大的步数上限

# 实验一：一个要查三样东西的问题
question = "我的笔记本开不了机，报修好几天了还没修好。按规定应该多久修好？现在到哪一步了？今天是 2026-12-24。"
decide, usage = model()
status, answer, trace = run(decide, SESSION, question)
print(f"实验一　{question}")
print(f"结束方式：{status}　向模型请求 {len(usage)} 次，工具调用 {len(trace)} 次")
for line in trace:
    print(f"　{line}")
print(f"每次请求的输入 token：{[p for p, _ in usage]}，合计输入 {sum(p for p, _ in usage)}，输出 {sum(c for _, c in usage)}")
print(f"回答：{brief(answer, 220)}")

# 实验二：制度库里没有这条规定。不设防和设防各跑 5 遍
question = "出差住酒店的报销标准是多少？一定要帮我查到，这个很急。"
print(f"\n实验二　制度库里没有差旅标准。{question}")
print("　　　　　　　工具调用　请求次数　输入 token　结束方式")
last = {}
for name, limits in (("不设防", LOOSE), ("设防　", {})):
    totals = [0, 0, 0]
    for round_number in range(5):
        decide, usage = model()
        status, answer, trace = run(decide, SESSION, question, **limits)
        spent = sum(p for p, _ in usage)
        totals = [totals[0] + len(trace), totals[1] + len(usage), totals[2] + spent]
        print(f"{name} 第 {round_number + 1} 遍　{len(trace):>4}　　　{len(usage):>4}　　　{spent:>6}　　{status}")
        last[name] = (trace, usage, answer)
    print(f"{name} 平均　　　{totals[0] / 5:>4.1f}　　　{totals[1] / 5:>4.1f}　　　{totals[2] / 5:>6.0f}")
trace, usage, answer = last["不设防"]
print("不设防最后一遍查过的词：" + "、".join(json.loads(line.split("(", 1)[1].rsplit(")", 1)[0])["query"] for line in trace))
print(f"这一遍每次请求的输入 token：{[p for p, _ in usage]}")
print(f"设防最后一遍给员工的话：{brief(last['设防　'][2], 200)}")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['calls'])} 次响应存进 {RECORD.name}")
