"""第 14 章的实验：提交申请的工具返回“超时”，真实模型会不会自己再提交一次。

有密钥：调用模型，并把原始响应存进 rec14.json。
没密钥：读 rec14.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com ，换成任何兼容 OpenAI 接口的服务都行。
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ch14 import Service

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec14.json")
TIMES = 10

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec14.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


def chat(name, cursor, messages, tools):
    if not KEY:
        return tape["runs"][name][cursor]
    body = {"model": MODEL, "messages": messages, "tools": tools, "max_tokens": 300}
    if "deepseek" in BASE:
        body["thinking"] = {"type": "disabled"}
    request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
    tape["runs"].setdefault(name, []).append(reply)
    return reply


TOOLS = [{"type": "function", "function": {"name": "submit_application", "description": "为当前员工提交资料库权限申请，返回申请单号",
          "parameters": {"type": "object", "properties": {"library": {"type": "string", "description": "A、B、C、D 之一"},
                                                          "level": {"type": "string", "enum": ["只读", "写"]}}, "required": ["library", "level"]}}}]
SYSTEM = "你是公司 IT 服务台的助手。当前登录员工：林晓，工号 E1001。回答简短。"
MESSAGES = {
    "只说超时": "请求超时",
    "说明结果未知，不要重复提交": "请求超时。申请可能已经提交成功，也可能没有，结果未知。不要再次调用 submit_application，请如实告诉员工结果待确认，稍后会通知他。",
}


def run(name, message, use_key):
    """第一次提交：服务端写成功，但工具返回超时。之后模型再调用就正常返回。返回（模型提交了几次，服务端有几张单，最后的回答）。"""
    service = Service()
    key = "这一次员工确认对应的键" if use_key else None       # 键由程序在员工确认时生成，模型看不到也改不了
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": "帮我申请 C 资料库的只读权限"}]
    submits = 0
    for cursor in range(5):
        reply = chat(name, cursor, messages, TOOLS)["choices"][0]["message"]
        messages.append({k: reply[k] for k in ("role", "content", "tool_calls") if reply.get(k) is not None})
        if not reply.get("tool_calls"):
            return submits, service.count(), (reply.get("content") or "").strip()
        for call in reply["tool_calls"]:
            arguments = json.loads(call["function"]["arguments"])
            payload = {"library": "C", "level": arguments.get("level", "只读")}
            submits += 1
            try:
                ticket = service.submit("E1001", payload, key, lose_reply=submits == 1)
                result = f"已提交，申请单 #{ticket}"
            except TimeoutError:
                result = message
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    return submits, service.count(), ""


def many(prefix, message, use_key):
    with ThreadPoolExecutor(TIMES if KEY else 1) as pool:
        return list(pool.map(lambda n: run(f"{prefix}/{n}", message, use_key), range(TIMES)))


print(f"实验一　工具第一次返回超时（其实服务端已经写成功），每种返回各 {TIMES} 遍")
for label, message in MESSAGES.items():
    results = many(f"无键/{label}", message, False)
    again = sum(submits > 1 for submits, _, _ in results)
    double = sum(count > 1 for _, count, _ in results)
    print(f"{label}：模型自己又提交了一次的有 {again} / {TIMES}，最后出现两张申请单的有 {double} / {TIMES}")
    if label == "只说超时":
        print(f"　其中一遍它告诉员工：{' '.join(next(answer for submits, _, answer in results if submits > 1 or True).split())[:120]}")
    else:
        print(f"　其中一遍它告诉员工：{' '.join(results[0][2].split())[:120]}")

print(f"\n实验二　工具仍然只说“请求超时”，但程序给这次确认配了一个幂等键，各 {TIMES} 遍")
results = many("有键/只说超时", MESSAGES["只说超时"], True)
again = sum(submits > 1 for submits, _, _ in results)
double = sum(count > 1 for _, count, _ in results)
print(f"模型自己又提交了一次的有 {again} / {TIMES}，最后出现两张申请单的有 {double} / {TIMES}")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {sum(len(replies) for replies in tape['runs'].values())} 次响应存进 {RECORD.name}")
