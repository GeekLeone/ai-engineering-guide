"""同一套工具定义、同一批话，分别发给两个模型，看它们发出的工具调用有哪些地方不一样。

有密钥：调用模型，并把原始响应存进 recE4.json。
没密钥：读 recE4.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
"""
import json
import os
import sys
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from chE4 import CASES, MODELS, SYSTEM, TOOL, check, normalize

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
RECORD = Path(__file__).with_name("recE4.json")
ROUNDS = 3

if KEY:
    tape = {"base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 recE4.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print("没有密钥，回放录制的响应\n")


def chat(name, model, messages):
    if not KEY:
        return tape["runs"][name]
    body = {"model": model, "messages": messages, "tools": [TOOL], "max_tokens": 500}
    if "deepseek" in BASE:
        body["thinking"] = {"type": "disabled"}
    request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
    tape["runs"][name] = reply
    return reply


jobs = [(model, number, round_number) for model in MODELS for number in range(len(CASES)) for round_number in range(ROUNDS)]


def do(job):
    model, number, round_number = job
    return chat(f"{model}/{number}/{round_number}", model, [{"role": "system", "content": SYSTEM}, {"role": "user", "content": CASES[number][0]}])


with ThreadPoolExecutor(6 if KEY else 1) as pool:
    replies = dict(zip(jobs, pool.map(do, jobs)))


def calls(reply):
    return [call["function"]["arguments"] for call in reply["choices"][0]["message"].get("tool_calls") or []]


print(f"{len(CASES)} 句话，每句发 {ROUNDS} 遍，两个模型用同一份工具定义")
print("发出调用的次数　调用总数　原样通过校验　整理后通过校验　和预期的值一致　模型")
summary = {}
for model in MODELS:
    mine = [replies[job] for job in jobs if job[0] == model]
    every = [(arguments, CASES[job[1]][1]) for job in jobs if job[0] == model for arguments in calls(replies[job])]
    raw = sum(not check(arguments)[1] for arguments, _ in every)
    fixed = sum(not check(normalize(arguments))[1] for arguments, _ in every)
    agree = sum(all(normalize(arguments).get(field) == value for field, value in expected.items()) for arguments, expected in every)
    summary[model] = (sum(bool(calls(reply)) for reply in mine), len(every), raw, fixed, agree)
    print(f"{summary[model][0]:>4} / {len(mine)}　　　　{len(every):>4}　　　{raw:>4}　　　　　　{fixed:>4}　　　　　　{agree:>4}　　　　　{model}")

print("\n没通过校验的原因（原样）")
problems = {}
for model in MODELS:
    counter = Counter(problem.split("：")[0] for job in jobs if job[0] == model for arguments in calls(replies[job]) for problem in check(arguments)[1])
    problems[model] = dict(counter)
    print(f"{model}：{'，'.join(f'{kind} {count} 次' for kind, count in counter.most_common()) or '无'}")

print("\n同一句话同一遍，两个模型逐字段比（标题不比）")
pairs = [(calls(replies[(MODELS[0], number, r)]), calls(replies[(MODELS[1], number, r)])) for number in range(len(CASES)) for r in range(ROUNDS)]
both = [(normalize(a[0]), normalize(b[0])) for a, b in pairs if a and b]
differ = Counter(field for a, b in both for field in ("priority", "due_date", "quantity", "notify") if a.get(field) != b.get(field))
same = sum(all(a.get(field) == b.get(field) for field in ("priority", "due_date", "quantity", "notify")) for a, b in both)
compare = {"pairs": len(pairs), "same": same, "one_side": sum(bool(a) != bool(b) for a, b in pairs), "priority": differ["priority"], "due_date": differ["due_date"], "quantity": differ["quantity"], "notify": differ["notify"]}
print(f"{len(pairs)} 对里：除标题外完全相同 {same} 对；一个调用了工具、另一个没调用 {compare['one_side']} 对；优先级不同 {differ['priority']} 对；日期不同 {differ['due_date']} 对；数量不同 {differ['quantity']} 对；抄送不同 {differ['notify']} 对")

print("\n同一句话，两个模型发出的调用（各取第一遍）")
for number, (said, expected) in enumerate(CASES):
    print(said)
    for model in MODELS:
        got = calls(replies[(model, number, 0)])
        text = " ".join((replies[(model, number, 0)]["choices"][0]["message"].get("content") or "").split())
        print(f"　{model}：{'　｜　'.join(got) if got else '没有调用工具，说：' + text[:60]}")

if KEY:
    tape["summary"], tape["problems"], tape["compare"] = summary, problems, compare
    tape["samples"] = {model: [calls(replies[(model, number, 0)]) for number in range(len(CASES))] for model in MODELS}
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['runs'])} 次响应存进 {RECORD.name}")
