"""第 03 章“线上遇到解析失败，怎么查”一节的实验：不开 JSON 模式会多出什么，输出上限太小会怎样。

有密钥：调用模型，并把原始响应存进 rec03b.json。没密钥：回放 rec03b.json。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
    LLM_MODEL     默认 deepseek-flash
"""
import contextlib
import io
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

with contextlib.redirect_stdout(io.StringIO()):      # ch03.py 一导入就会把自己的演示跑一遍，这里用不着那些输出
    from ch03 import extract

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec03b.json")

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec03b.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


def chat(name, messages, **options):
    if not KEY:
        return tape["runs"][name]
    body = {"model": MODEL, "messages": messages, **options}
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


def parses(text):
    try:
        json.loads(text)
        return True
    except ValueError:
        return False


SYSTEM = "你是公司 IT 服务台的助手。判断员工想做什么，用 JSON 回答，字段是 action 和 project。"
SAID = "帮我申请加入 B 项目"
SENTENCES = ["我现在能进 A 项目的资料库吗", "B 项目的资料库我进不去，帮我开一下", "我换了项目组，资料库打不开了", "帮我申请 D 项目",
             "查一下 C 项目我有没有权限", "帮我把张伟从 B 项目里移出去", "申请加入 A 项目", "A 项目和 C 项目我都要查一下"]
BATCH = "把下面 8 句话逐句分类，输出 JSON：{\"items\": [{\"text\": 原话, \"action\": 动作, \"project\": 项目}]}\n" + "\n".join(SENTENCES)

jobs = [(f"plain/{i}", [{"role": "system", "content": SYSTEM}, {"role": "user", "content": SAID}], {}) for i in range(10)]
jobs += [(f"mode/{i}", [{"role": "system", "content": SYSTEM}, {"role": "user", "content": SAID}], {"response_format": {"type": "json_object"}}) for i in range(10)]
jobs += [(f"cut/{limit}", [{"role": "system", "content": SYSTEM}, {"role": "user", "content": BATCH}], {"response_format": {"type": "json_object"}, "max_tokens": limit}) for limit in (100, 2000)]
with ThreadPoolExecutor(5 if KEY else 1) as pool:
    replies = dict(zip([job[0] for job in jobs], pool.map(lambda job: chat(job[0], job[1], **job[2]), jobs)))
text = lambda name: replies[name]["choices"][0]["message"]["content"] or ""

print("实验一　同一句话发 10 次，提示词里写了“用 JSON 回答”")
for label, prefix in (("不开 JSON 模式", "plain"), ("打开 JSON 模式", "mode")):
    answers = [text(f"{prefix}/{i}") for i in range(10)]
    print(f"{label}：带 ``` 围栏的 {sum('```' in answer for answer in answers)} 次，直接 json.loads 成功 {sum(map(parses, answers))} 次，先取出花括号里的内容再解析成功 {sum(parses(extract(answer)) for answer in answers)} 次")
print("不开 JSON 模式的第一次回答，原样：")
print(text("plain/0"))

print("\n实验二　一次分类 8 句话，输出上限分别设成 100 和 2000 个 token")
for limit in (100, 2000):
    name = f"cut/{limit}"
    choice, raw = replies[name]["choices"][0], text(name)
    print(f"max_tokens={limit}：finish_reason 是 {choice['finish_reason']}，写了 {replies[name]['usage']['completion_tokens']} 个 token，json.loads {'成功' if parses(raw) else '失败'}")
    if not parses(raw):
        print("　输出的最后 40 个字符：" + raw[-40:].replace("\n", " "))
        kept = raw[:raw.rfind("}") + 1] + "]}"
        if parses(kept):
            print(f"　如果程序替它把括号补上：能解析了，里面有 {len(json.loads(kept)['items'])} 句，原本该有 {len(SENTENCES)} 句")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['runs'])} 次响应存进 {RECORD.name}")
