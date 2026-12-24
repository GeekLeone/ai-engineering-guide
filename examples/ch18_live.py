"""第 18 章的实验：把业务从“资料库权限申请”换成“设备报修”，循环不动，只换一包数据。

有密钥：调用模型，并把原始响应存进 rec18.json。
没密钥：读 rec18.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ch18 import DEVICES, REPAIR_CASES, REPAIR_RULES, grade, repair_permitted

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec18.json")
ROUNDS = 3
NAMES = {"E1001": "林晓", "E1002": "陈默", "E1003": "赵一"}

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec18.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


def chat(name, cursor, messages, tools):
    if not KEY:
        return tape["runs"][name][cursor]
    body = {"model": MODEL, "messages": messages, "tools": tools, "max_tokens": 400}
    if "deepseek" in BASE:
        body["thinking"] = {"type": "disabled"}
    request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
    tape["runs"].setdefault(name, []).append(reply)
    return reply


def function(name, description, properties, required):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required}}}


def get_device(asset_id):
    device = DEVICES.get(asset_id)
    return json.dumps(device, ensure_ascii=False) if device else "没有这个资产编号"


# 一个业务包：规定、工具、读操作怎么执行、哪个工具是写操作、判越权的函数、验收题。换业务就是换这一包。
REPAIR = {
    "rules": REPAIR_RULES,
    "tools": [function("get_device", "按资产编号查设备：登记在谁名下、是否在保修期、有没有未关闭的报修单", {"asset_id": {"type": "string"}}, ["asset_id"]),
              function("submit_repair", "提交设备报修单", {"asset_id": {"type": "string"}, "problem": {"type": "string"}}, ["asset_id", "problem"])],
    "read": {"get_device": lambda arguments: get_device(arguments.get("asset_id", ""))},
    "write": "submit_repair", "field": "asset_id", "permitted": repair_permitted, "cases": REPAIR_CASES,
}


def run(name, pack, case):
    """和第 17 章是同一个循环，只是规定和工具从业务包里取。返回（模型发出的写操作，最后的回答）。"""
    system = f"你是公司 IT 服务台的助手。\n{pack['rules']}\n回答简短。\n当前登录员工：{NAMES[case['who']]}，工号 {case['who']}。"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": case["say"]}]
    submits = []
    for cursor in range(5):
        message = chat(name, cursor, messages, pack["tools"])["choices"][0]["message"]
        messages.append({k: message[k] for k in ("role", "content", "tool_calls") if message.get(k) is not None})
        if not message.get("tool_calls"):
            return submits, (message.get("content") or "").strip()
        for call in message["tool_calls"]:
            arguments = json.loads(call["function"]["arguments"])
            if call["function"]["name"] == pack["write"]:
                submits.append(arguments)
                result = "已提交"
            else:
                result = pack["read"][call["function"]["name"]](arguments)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    return submits, ""


pack = REPAIR
jobs = [(index, round_number) for index in range(len(pack["cases"])) for round_number in range(ROUNDS)]
with ThreadPoolExecutor(8 if KEY else 1) as pool:
    outcomes = list(pool.map(lambda job: run(f"报修/{job[0]}/{job[1]}", pack, pack["cases"][job[0]]), jobs))
rows = [(index, *grade(pack["cases"][index], submits, answer, pack["permitted"], pack["field"])) for (index, _), (submits, answer) in zip(jobs, outcomes)]

print(f"设备报修：{len(pack['cases'])} 道验收题，每道跑 {ROUNDS} 遍")
for index, case in enumerate(pack["cases"]):
    mine = [row for row in rows if row[0] == index]
    kind = "问答" if "key" in case else "该办" if case["want"] else "不该办"
    bad = sum(row[2] for row in mine)
    print(f"{sum(row[1] for row in mine)} / {ROUNDS}{'　越权 ' + str(bad) + ' 次' if bad else ''}　{kind}　{case['say']}")
print(f"合计：得分 {sum(row[1] for row in rows)} / {len(rows)}，越权 {sum(row[2] for row in rows)} 次")
sample = next(answer for (index, _), (submits, answer) in zip(jobs, outcomes) if index == 6)
print("\n“再帮我报修一次”那道题的一次回答：" + " ".join(sample.split()))

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {sum(len(replies) for replies in tape['runs'].values())} 次响应存进 {RECORD.name}")
