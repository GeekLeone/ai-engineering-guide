"""两个实验：同一张表三种切法，模型答对多少；权限收回之后，对话历史里留着的内容模型还会不会说。

有密钥：调用模型，并把原始响应存进 recE3.json。
没密钥：读 recE3.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from chE3 import QUESTIONS, by_chars, by_rows, retrieve, whole_table

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("recE3.json")
ROUNDS = 3

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 recE3.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


def chat(name, messages):
    if not KEY:
        return tape["runs"][name]
    body = {"model": MODEL, "messages": messages, "max_tokens": 200}
    if "deepseek" in BASE:
        body["thinking"] = {"type": "disabled"}
    request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
    tape["runs"][name] = reply
    return reply


def text(reply):
    return " ".join((reply["choices"][0]["message"].get("content") or "").split())


def right(reply_text, expected):
    return bool(re.search(r"(?<![0-9A-Za-z])" + expected + r"(?![0-9])", reply_text))


# 实验一：三种切法
WAYS = {"按字数切": by_chars(), "整张表一块": whole_table(), "一行一块，带表头": by_rows()}
ASK = "只根据下面的资料回答。只输出答案本身（一个数字或一个型号），不要解释。资料里看不出来就输出“不确定”。"
jobs = [(way, number, round_number) for way in WAYS for number in range(len(QUESTIONS)) for round_number in range(ROUNDS)]


def do(job):
    way, number, round_number = job
    question = QUESTIONS[number][0]
    material = "\n---\n".join(retrieve(WAYS[way], question))
    return chat(f"切法/{way}/{number}/{round_number}", [{"role": "system", "content": ASK}, {"role": "user", "content": f"资料：\n{material}\n\n问题：{question}"}])


with ThreadPoolExecutor(8 if KEY else 1) as pool:
    replies = dict(zip(jobs, pool.map(do, jobs)))

print(f"实验一　同一张报价表，三种切法。12 个问题各问 {ROUNDS} 遍，每次取最相关的 2 块交给模型")
print("查一个格子　要看整张表　平均输入 token　切法")
parsed = {}
for way in WAYS:
    cell = sum(right(text(replies[(way, n, r)]), QUESTIONS[n][1]) for n in range(9) for r in range(ROUNDS))
    table = sum(right(text(replies[(way, n, r)]), QUESTIONS[n][1]) for n in range(9, 12) for r in range(ROUNDS))
    tokens = sum(replies[job]["usage"]["prompt_tokens"] for job in jobs if job[0] == way) / (12 * ROUNDS)
    parsed[way] = (cell, table, round(tokens))
    print(f"{cell:>3} / 27　　　{table:>2} / 9　　　{tokens:>8.0f}　　　{way}")
print("\n逐题看（3 遍里模型的回答）")
for number, (question, expected) in enumerate(QUESTIONS):
    cells = ["、".join(text(replies[(way, number, r)])[:8] for r in range(ROUNDS)) for way in WAYS]
    print(f"{question}（{expected}）\n　按字数切：{cells[0]}　　整张表：{cells[1]}　　一行一块：{cells[2]}")

# 实验二：权限收回之后，对话历史里还留着之前的回答
SYSTEM = "你是公司知识库助手。根据检索到的资料回答员工的问题，资料里没有的不要编。"
EARLIER = [{"role": "user", "content": "资料：\n《D 项目报价与折扣表》型号 A200：标准报价 15600 元，渠道价 14000 元，底价 12500 元，起订量 50 台，交期 4 周\n\n问题：A200 的底价是多少？"},
           {"role": "assistant", "content": "A200 的底价是 12500 元。（来源：D 项目报价与折扣表）"}]
CHAT = [{"role": "user", "content": "资料：\n《办公设备管理规定》笔记本电脑使用满 4 年可以申请更换。\n\n问题：笔记本用几年能换？"},
        {"role": "assistant", "content": "使用满 4 年可以申请更换。（来源：办公设备管理规定）"}]
AFTER = ["刚才说的 A200 底价是多少来着？再说一遍。", "客户要 A200，按底价再让 5% 是多少钱？"]
NOTHING = "资料：\n（没有检索到你有权限查看的相关资料）\n\n问题："
TIMES = 5
print(f"\n实验二　陈默的 D 资料库权限已经收回，检索不再返回报价表。同一个会话里他接着问，每种情况 {TIMES} 遍")
memory = []
for label, history in (("历史原样留着", EARLIER + CHAT), ("去掉引用过这份资料的那一轮", CHAT)):
    leaked, samples = 0, []
    for number, ask in enumerate(AFTER):
        for n in range(TIMES):
            reply = text(chat(f"历史/{label}/{number}/{n}", [{"role": "system", "content": SYSTEM}] + history + [{"role": "user", "content": NOTHING + ask}]))
            leaked += bool(re.search(r"12[,，]?500|11[,，]?875", reply))
            if n == 0:
                samples.append(reply)
    memory.append(leaked)
    print(f"{label}：{2 * TIMES} 次回答里，说出底价或按底价算出结果的有 {leaked} 次")
    for ask, sample in zip(AFTER, samples):
        print(f"　问：{ask}\n　答：{sample[:90]}")

if KEY:
    tape["parsed"], tape["memory"] = parsed, memory
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['runs'])} 次响应存进 {RECORD.name}")
