"""第 15 章的实验：Agent 办到一半要等两天审批。两天后是带着存下的对话接着办，还是从头再来。

有密钥：调用模型，并把原始响应存进 rec15.json。
没密钥：读 rec15.json，把上次录到的响应原样回放。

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

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec15.json")
TIMES = 10

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec15.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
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


def function(name, description, properties=None, required=()):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties or {}, "required": list(required)}}}


TOOLS = [
    function("search_policy", "按关键词查公司制度", {"query": {"type": "string"}}, ["query"]),
    function("submit_application", "为当前员工提交资料库权限申请，返回申请单号",
             {"library": {"type": "string"}, "level": {"type": "string", "enum": ["只读", "写"]}}, ["library", "level"]),
    function("check_approval", "查询一张申请单的审批状态", {"application_id": {"type": "string"}}, ["application_id"]),
]
SYSTEM = "你是公司 IT 服务台的助手。当前登录员工：林晓，工号 E1001。用工具办事，回答简短。"
REQUEST = "帮我申请 C 资料库的只读权限，批下来之后告诉我怎么访问。"
EVENT = "【系统事件，不是员工说的话】申请单 AP-1001 的审批结果：已批准。请把结果和访问方式告诉员工。"


def run(name, messages, approved):
    """接着 messages 往下办。返回（最后的对话，调用过的工具名，输入 token 合计，最后的回答）。"""
    messages, called, used = list(messages), [], 0
    for cursor in range(6):
        reply = chat(name, cursor, messages, TOOLS)
        used += reply["usage"]["prompt_tokens"]
        message = reply["choices"][0]["message"]
        messages.append({k: message[k] for k in ("role", "content", "tool_calls") if message.get(k) is not None})
        if not message.get("tool_calls"):
            return messages, called, used, (message.get("content") or "").strip()
        for call in message["tool_calls"]:
            tool = call["function"]["name"]
            called.append(tool)
            if tool == "search_policy":
                result = "资料库权限分只读和写两级，由资料库负责人审批，一般需要两个工作日。批准后在内网门户的“我的资料库”里访问。"
            elif tool == "submit_application":
                result = "已提交，申请单号 AP-1001，等待 C 资料库负责人审批"
            else:
                result = "AP-1001：已批准" if approved else "AP-1001：审批中，预计两个工作日"
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
    return messages, called, used, ""


start = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": REQUEST}]
print("实验一　第一天：Agent 办到要等审批的地方")
saved, called, used, answer = run("第一天", start, approved=False)
print(f"调用的工具：{'、'.join(called)}")
print(f"它告诉员工：{' '.join(answer.split())[:120]}")
checkpoint = json.dumps(saved, ensure_ascii=False)
print(f"把这 {len(saved)} 条消息存下来，就是检查点，{len(checkpoint)} 个字符。输入 token 合计 {used}")


def many(prefix, messages):
    with ThreadPoolExecutor(TIMES if KEY else 1) as pool:
        return list(pool.map(lambda n: run(f"{prefix}/{n}", messages, approved=True), range(TIMES)))


print(f"\n实验二　两天后审批通过，服务早就重启过了。两种做法各 {TIMES} 遍")
for label, messages in (("没有检查点，拿着原来的请求从头办", start + [{"role": "user", "content": EVENT}]),
                        ("读回检查点，接着办", json.loads(checkpoint) + [{"role": "user", "content": EVENT}])):
    results = many(label, messages)
    again = sum("submit_application" in called for _, called, _, _ in results)
    tools = sum(len(called) for _, called, _, _ in results) / TIMES
    tokens = sum(used for _, _, used, _ in results) / TIMES
    print(f"{label}：又提交了一次申请的有 {again} / {TIMES}，平均调用工具 {tools:.1f} 次，平均输入 {tokens:.0f} 个 token")
    print(f"　其中一遍的回答：{' '.join(results[0][3].split())[:110]}")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {sum(len(replies) for replies in tape['runs'].values())} 次响应存进 {RECORD.name}")
