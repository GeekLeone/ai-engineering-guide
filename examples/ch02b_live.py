"""第 02 章“线上遇到这三种情况，怎么查”一节的实验：温度 0 时长回答稳不稳，输出上限太小会怎样，中文和英文各占多少 token。

有密钥：调用模型，并把原始响应存进 rec02b.json。没密钥：回放 rec02b.json。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec02b.json")

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec02b.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


def chat(name, content, **options):
    if not KEY:
        return tape["runs"][name]
    body = {"model": MODEL, "messages": [{"role": "user", "content": content}], **options}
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


ASK = "公司规定：入职满一年每年有 10 天年假，没休完的最多结转 5 天，到次年 3 月底作废。用 150 字左右把这条规定讲给新员工听。"
SHORT = "公司规定：入职满一年每年有 10 天年假。新员工小王入职两年了，他今年有几天年假？只回答一个数字。"
ZH = "员工入职满一年后，每年享有十天带薪年假。当年没有休完的年假，最多可以结转五天到下一年，结转的部分必须在次年三月三十一日之前休完，过期作废。申请年假需要提前三个工作日在系统里提交，由直属主管审批。"
EN = "After one full year of employment, each employee is entitled to ten days of paid annual leave per year. Up to five unused days may be carried over to the following year and must be taken before March 31, after which they expire. Leave requests must be submitted in the system three working days in advance and approved by the direct manager."
CODE = '{"employee_id": "E1002", "leave_type": "annual", "start": "2026-12-28", "end": "2026-12-31", "days": 4, "approver": "E0457", "ticket": "HR-2026-118273"}'

jobs = [(f"long/{i}", ASK, {"temperature": 0}) for i in range(10)] + [(f"short/{i}", SHORT, {"temperature": 0}) for i in range(10)]
jobs += [("cut", ASK, {"temperature": 0, "max_tokens": 40})]
jobs += [(f"count/{name}", sample, {"max_tokens": 1}) for name, sample in (("base", "。"), ("zh", ZH), ("en", EN), ("code", CODE))]
with ThreadPoolExecutor(5 if KEY else 1) as pool:
    replies = dict(zip([job[0] for job in jobs], pool.map(lambda job: chat(job[0], job[1], **job[2]), jobs)))
text = lambda name: replies[name]["choices"][0]["message"]["content"] or ""

print("实验一　温度 0，同一个请求发 10 次")
for label, prefix in (("只回答一个数字", "short"), ("写 150 字左右", "long")):
    answers = [text(f"{prefix}/{i}") for i in range(10)]
    kinds = Counter(answers)
    print(f"{label}：10 次里有 {len(kinds)} 种不同的回答，最多的一种出现 {kinds.most_common(1)[0][1]} 次")
longs = [text(f"long/{i}") for i in range(10)]
same = min(next((n for n, (a, b) in enumerate(zip(longs[0], other)) if a != b), min(len(longs[0]), len(other))) for other in longs[1:])
print(f"10 段长回答的前 {same} 个字完全相同，之后开始分岔")
for answer, count in Counter(longs).most_common():
    print(f"　{count} 次的结尾：……{answer[same - 8:].strip()}")
print("system_fingerprint：" + "，".join(sorted({str(replies[f'long/{i}'].get('system_fingerprint')) for i in range(10)})))

print("\n实验二　同样的请求，把 max_tokens 设成 40")
choice = replies["cut"]["choices"][0]
print(f"finish_reason 是 {choice['finish_reason']}，写了 {replies['cut']['usage']['completion_tokens']} 个 token")
print("回答：" + text("cut").replace("\n", " "))
print(f"不设上限时 finish_reason 是 {replies['long/0']['choices'][0]['finish_reason']}，写了 {replies['long/0']['usage']['completion_tokens']} 个 token")

print("\n实验三　同样多的内容，各占多少 token")
base = replies["count/base"]["usage"]["prompt_tokens"]
for label, name, sample in (("中文制度", "zh", ZH), ("同一段的英文", "en", EN), ("一段带编号和日期的 JSON", "code", CODE)):
    tokens = replies[f"count/{name}"]["usage"]["prompt_tokens"] - base + 1
    print(f"{label}：{len(sample)} 个字符，约 {tokens} 个 token，每个 token {len(sample) / tokens:.1f} 个字符")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['runs'])} 次响应存进 {RECORD.name}")
