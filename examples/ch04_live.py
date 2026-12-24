"""在真实模型上重做第 02 章的实验。

有密钥：调用模型，并把原始响应存进 rec04.json。
没密钥：读 rec04.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com ，换成任何兼容 OpenAI 接口的服务都行。
    LLM_MODEL     默认 deepseek-flash
"""
import json
import math
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec04.json")

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "calls": []}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec04.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")
position = 0


def chat(messages, **options):
    """发一次请求，返回接口给的整份响应。"""
    global position
    body = {"model": MODEL, "messages": messages, **options}
    if "deepseek" in BASE:
        # DeepSeek 默认开着思考模式，这时温度不起作用。做采样实验要先关掉。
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
    return reply["choices"][0]["message"]["content"].strip()


def candidates(reply):
    """回答的第一个 token 有哪些候选，各占多大概率。"""
    first = reply["choices"][0]["logprobs"]["content"][0]
    return [(c["token"], math.exp(c["logprob"])) for c in first["top_logprobs"]]


def show(reply):
    print("   ".join(f"{token!r} {p:.1%}" for token, p in candidates(reply)))


RULE = "你是公司的年假助手。只回答一个阿拉伯数字，不要写别的。"
QUESTION = "问题：我入职两年了，今年有几天年假？"
TWO_VERSIONS = (
    "资料一：入职满一年，每年有 5 天年假。\n"
    "资料二：入职满一年，每年有 10 天年假。\n"
)
MARKED = (
    "资料一（2023 年版，已废止）：入职满一年，每年有 5 天年假。\n"
    "资料二（2026 年版，现行）：入职满一年，每年有 10 天年假。\n"
)


def ask(material, temperature, **options):
    messages = [
        {"role": "system", "content": RULE},
        {"role": "user", "content": material + QUESTION},
    ]
    return chat(messages, temperature=temperature, max_tokens=8, **options)


# 实验一：模型把一句话切成了哪些 token
sentence = "入职满一年，每年有 10 天年假。"
reply = chat(
    [{"role": "user", "content": "原样重复下面这句话，不要加任何内容：\n" + sentence}],
    temperature=0, max_tokens=60, logprobs=True,
)
pieces = [item["token"] for item in reply["choices"][0]["logprobs"]["content"]]
print("实验一　一句话切成了哪些 token")
print("|".join(pieces))
print(f"{len(sentence)} 个字符，模型写了 {reply['usage']['completion_tokens']} 个 token")

# 实验二：两份资料互相矛盾，模型心里的候选是什么
print("\n实验二　两份资料没标新旧，第一个 token 的候选")
show(ask(TWO_VERSIONS, 1, logprobs=True, top_logprobs=5))

# 实验三：同一个问题在三种温度下各问 20 次
print("\n实验三　同一个问题各问 20 次")
for temperature in [0, 1, 1.5]:
    counts = {}
    for _ in range(20):
        answer = text(ask(TWO_VERSIONS, temperature))
        counts[answer] = counts.get(answer, 0) + 1
    ranked = sorted(counts.items(), key=lambda pair: -pair[1])
    print(f"温度 {temperature:<3} | " + "，".join(f"{a!r} {n} 次" for a, n in ranked))

# 实验四：不动温度，只把哪份资料现行写清楚
print("\n实验四　标明新旧之后，第一个 token 的候选")
show(ask(MARKED, 1, logprobs=True, top_logprobs=5))

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1), encoding="utf8")
    print(f"\n已把 {len(tape['calls'])} 次响应存进 {RECORD.name}")
