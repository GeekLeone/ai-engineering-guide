"""在真实模型上重做第 05 章的实验。

有密钥：调用模型，并把原始响应存进 rec05.json。
没密钥：读 rec05.json，把上次录到的响应原样回放。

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

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec05.json")

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "calls": []}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec05.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")
position = 0


def chat(messages, **options):
    """发一次请求，返回接口给的整份响应。"""
    global position
    body = {"model": MODEL, "messages": messages, **options}
    if "deepseek" in BASE:
        # DeepSeek 默认开着思考模式，回答会慢很多。这里的问答用不着，关掉。
        body["thinking"] = {"type": "disabled"}
    if not KEY:
        reply = tape["calls"][position]
        position += 1
        return reply
    request = urllib.request.Request(
        BASE + "/chat/completions",
        data=json.dumps(body).encode("utf8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
    tape["calls"].append(reply)
    return reply


def text(reply):
    return (reply["choices"][0]["message"]["content"] or "").strip()


from ch05 import LEAVE_V2, LEAVE_V3, TRAVEL, RD, add, fixed_chunks, score, search

SYSTEM = "你是公司制度问答助手。只根据资料回答员工的问题，回答要简短，不超过两句话。资料里找不到答案时，直接说资料里没有。"
TODAY = "2026-12-24"


def ask(question, materials):
    """把挑出来的资料和问题一起发给模型，返回它的回答。"""
    content = "资料：\n" + "\n\n".join(f"【{i}】{m}" for i, m in enumerate(materials, 1)) + "\n\n问题：" + question
    reply = chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": content}],
                 temperature=0, max_tokens=200)
    return " ".join(text(reply).split())


def show(materials):
    for i, m in enumerate(materials, 1):
        print(f"    【{i}】" + m.replace("\n", "\n        "))


index = []
for document in (LEAVE_V2, TRAVEL, RD, LEAVE_V3):
    add(index, document)

# 实验一：同一份差旅标准，两种切法
question = "经理去上海出差，住宿每晚最多能报多少？"
print("实验一　" + question)
pieces = fixed_chunks(TRAVEL, 80)
pieces.sort(key=lambda piece: -score(question, piece))
print("每 80 个字切一刀，挑出最像的 2 块：")
show(pieces[:2])
print("模型：" + ask(question, pieces[:2]))
table = [piece for piece in pieces if "经理 |" in piece]
print("就算把带着“经理”那一行的块直接交给它：")
show(table)
print("模型：" + ask(question, table))
hits = search(index, question, TODAY, "市场部", top=2)
print("按标题切，挑出最像的 2 块：")
show([hit["text"] for hit in hits])
print("模型：" + ask(question, [hit["text"] for hit in hits]))

# 实验二：新旧两版都在库里
question = "我入职两年，今年有几天年假？"
print("\n实验二　" + question)
everything = sorted(index, key=lambda record: -score(question, record["text"]))[:3]
print("不看版本，挑出最像的 3 块：")
show([record["text"] for record in everything])
print("模型：" + ask(question, [record["text"] for record in everything]))
current = search(index, question, TODAY, "市场部", top=2)
print("不看版本，只挑最像的 1 块：")
show([everything[0]["text"]])
print("模型：" + ask(question, [everything[0]["text"]]))
print("只在今天有效的块里挑 2 块：")
show([f"（{hit['version']}，{hit['since']} 起生效）" + hit["text"] for hit in current])
print("模型：" + ask(question, [hit["text"] for hit in current]))
old = search(index, question, TODAY, "市场部", version="v2", top=2)
print("指定查 v2，模型：" + ask(question, [hit["text"] for hit in old]))

# 实验三：块里带不带标题
question = "请年假要提前几天申请？"
print("\n实验三　" + question)
valid = search(index, question, TODAY, "市场部", top=20)
bare = sorted(valid, key=lambda record: -score(question, record["text"]))[:3]
print("块里只有正文，挑出最像的 3 块：")
show([record["text"] for record in bare])
print("模型：" + ask(question, [record["text"] for record in bare]))
titled = search(index, question, TODAY, "市场部", top=3)
print("块里带上标题路径，挑出最像的 3 块：")
show([f"[{hit['path']}]\n{hit['text']}" for hit in titled])
print("模型：" + ask(question, [f"[{hit['path']}]\n{hit['text']}" for hit in titled]))

# 实验四：适用部门
question = "昨天是工作日，我加班了 3 小时，可以调休吗？"
print("\n实验四　提问的是市场部的林然：" + question)
anyone = sorted(valid + [r for r in index if r["scope"] == "研发中心"],
                key=lambda record: -score(question, record["path"] + record["text"]))[:2]
print("不看适用范围，挑出最像的 2 块：")
show([record["text"] for record in anyone])
print("模型：" + ask(question, [record["text"] for record in anyone]))
mine = search(index, question, TODAY, "市场部", top=2)
print("只挑适用于市场部的 2 块：")
show([hit["text"] for hit in mine])
print("模型：" + ask(question, [hit["text"] for hit in mine]))

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['calls'])} 次响应存进 {RECORD.name}")
