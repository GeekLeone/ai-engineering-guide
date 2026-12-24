"""第 16 章的实验：给 Agent 的每一步计时、记 token，再量流式输出、并发和每个成功任务的费用。

有密钥：调用模型，并把原始响应和实测耗时存进 rec16.json。
没密钥：读 rec16.json，把上次录到的响应和耗时原样回放（不会真的等待）。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com ，换成任何兼容 OpenAI 接口的服务都行。
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ch16 import PRICE, cost, first_error, percentile, tree

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec16.json")

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec16.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


def post(body):
    if "deepseek" in BASE:
        body["thinking"] = {"type": "disabled"}
    request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    try:
        return urllib.request.urlopen(request, timeout=120)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")


def chat(name, cursor, messages, tools=None, max_tokens=300):
    """返回（响应，这次请求花了多少毫秒）。"""
    if not KEY:
        saved = tape["runs"][name][cursor]
        return saved["reply"], saved["ms"]
    body = {"model": MODEL, "messages": messages, "max_tokens": max_tokens}
    if tools:
        body["tools"] = tools
    started = time.perf_counter()
    with post(body) as response:
        reply = json.load(response)
    ms = round((time.perf_counter() - started) * 1000)
    tape["runs"].setdefault(name, []).append({"reply": reply, "ms": ms})
    return reply, ms


def function(name, description, properties, required):
    return {"type": "function", "function": {"name": name, "description": description,
            "parameters": {"type": "object", "properties": properties, "required": required}}}


TOOLS = [
    function("get_ticket", "查看当前员工的一张工单", {"ticket_id": {"type": "string"}}, ["ticket_id"]),
    function("search_policy", "按关键词查公司制度", {"query": {"type": "string"}}, ["query"]),
    function("get_device", "到资产系统查一台设备的保修信息", {"asset_id": {"type": "string"}}, ["asset_id"]),
]
SYSTEM = "你是公司 IT 服务台的助手。当前登录员工：林晓，工号 E1001。用工具查清再回答，回答简短。"
QUESTION = "我的工单 T-1001 现在到哪一步了？这台笔记本 NB-20391 还在保修期吗？按制度报修多久该处理完？"
DELAY = {"get_ticket": 350, "search_policy": 800, "get_device": 2600}       # 三个下游各自要多久（毫秒）。资产系统是个老系统


def call_tool(name, arguments, broken):
    if KEY:
        time.sleep(DELAY[name] / 1000)
    if name in broken:
        return False, "资产系统返回 503，暂时不可用"
    if name == "get_ticket":
        return True, "T-1001　笔记本开机慢　状态：处理中　处理人：张工　提交于 12 月 22 日"
    if name == "search_policy":
        return True, "《报修管理规定》普通报修在 3 个工作日内处理完毕，紧急报修在 4 小时内响应。"
    return True, "NB-20391　ThinkPad X1　保修到 2027 年 6 月 30 日"


def run(name, parallel=False, broken=()):
    """办一次任务，记下每一步。返回（轨迹，回答）。轨迹里每一项是一个步骤：名字、类型、耗时、状态、token。"""
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": QUESTION}]
    spans, answer = [], ""
    for cursor in range(5):
        reply, ms = chat(name, cursor, messages, TOOLS)
        usage, message = reply["usage"], reply["choices"][0]["message"]
        spans.append({"name": f"模型请求 {cursor + 1}", "kind": "model", "ms": ms, "ok": True, "input": usage["prompt_tokens"],
                      "output": usage["completion_tokens"], "cached": usage.get("prompt_cache_hit_tokens", 0)})
        messages.append({k: message[k] for k in ("role", "content", "tool_calls") if message.get(k) is not None})
        calls = message.get("tool_calls") or []
        if not calls:
            answer = (message.get("content") or "").strip()
            break
        jobs = [(call, call["function"]["name"], json.loads(call["function"]["arguments"])) for call in calls]
        with ThreadPoolExecutor(len(jobs) if parallel else 1) as pool:
            results = list(pool.map(lambda job: call_tool(job[1], job[2], broken), jobs))
        group = len(spans)
        for (call, tool, arguments), (ok, text) in zip(jobs, results):
            spans.append({"name": f"{tool}({json.dumps(arguments, ensure_ascii=False)})", "kind": "tool", "ms": DELAY[tool], "ok": ok, "note": "" if ok else text,
                          "group": group, "parallel": parallel})
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": text if ok else "调用失败：" + text})
    return spans, answer


def total(spans):
    """整个任务花了多久：同一批并行的工具只算最慢的那个。"""
    ms, seen = 0, {}
    for span in spans:
        if span.get("parallel"):
            seen[span["group"]] = max(seen.get(span["group"], 0), span["ms"])
        else:
            ms += span["ms"]
    return ms + sum(seen.values())


print("实验一　给每一步计时。三个工具一个一个地调")
spans, answer = run("轨迹/串行")
print(tree(spans))
model = sum(span["ms"] for span in spans if span["kind"] == "model")
print(f"合计 {total(spans) / 1000:.1f} 秒：模型 {model / 1000:.1f} 秒，工具 {(total(spans) - model) / 1000:.1f} 秒")
print(f"输入 token 合计 {sum(s.get('input', 0) for s in spans)}，其中命中缓存 {sum(s.get('cached', 0) for s in spans)}")
serial = total(spans)

print("\n实验二　同一个任务，模型一次要求调的几个工具同时去调")
spans, _ = run("轨迹/并行", parallel=True)
print(f"合计 {total(spans) / 1000:.1f} 秒，原来是 {serial / 1000:.1f} 秒")

print("\n实验三　资产系统出了故障")
spans, answer = run("轨迹/故障", parallel=True, broken=("get_device",))
print(tree(spans))
bad = first_error(spans)
print(f"第一个出错的步骤：{bad['name']}　{bad['note']}")
print(f"助手的回答：{' '.join(answer.split())[:140]}")


def stream(name):
    """流式请求。返回（第一个字出来用了多少毫秒，全部出完用了多少毫秒，一共多少个字）。"""
    if not KEY:
        saved = tape["runs"][name][0]
        return saved["first"], saved["ms"], saved["chars"]
    body = {"model": MODEL, "stream": True, "max_tokens": 400,
            "messages": [{"role": "user", "content": "用大约 300 字向新员工介绍报修流程：先自查，再提单，写清资产编号和现象，紧急情况怎么标注。"}]}
    started, first, chars = time.perf_counter(), None, 0
    with post(body) as response:
        for raw in response:
            line = raw.decode("utf8").strip()
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            choices = json.loads(line[5:]).get("choices") or [{}]
            piece = (choices[0].get("delta") or {}).get("content") or ""
            if piece and first is None:
                first = round((time.perf_counter() - started) * 1000)
            chars += len(piece)
    ms = round((time.perf_counter() - started) * 1000)
    tape["runs"][name] = [{"first": first, "ms": ms, "chars": chars}]
    return first, ms, chars


print("\n实验四　流式输出：一段 300 字左右的回答，测 3 次")
for n in range(3):
    first, ms, chars = stream(f"流式/{n}")
    print(f"第一个字 {first / 1000:.2f} 秒，全部出完 {ms / 1000:.2f} 秒，共 {chars} 个字")

print("\n实验五　同时发起的请求数不同，单个请求要多久（每档 16 个请求）")
SHORT = [{"role": "user", "content": "用一句话解释什么是幂等。"}]
print("同时进行　中位数　　P95　　　最慢")
for level in (1, 4, 16):
    with ThreadPoolExecutor(level if KEY else 1) as pool:
        times = list(pool.map(lambda n: chat(f"并发{level}/{n}", 0, SHORT, max_tokens=60)[1], range(16)))
    print(f"{level:>4} 个　　{percentile(times, 50) / 1000:.2f} 秒　{percentile(times, 95) / 1000:.2f} 秒　{max(times) / 1000:.2f} 秒")

print("\n实验六　12 次任务，其中 3 次碰上资产系统故障。算每个成功任务的费用")
done = spent_in = spent_out = 0
with ThreadPoolExecutor(6 if KEY else 1) as pool:
    results = list(pool.map(lambda n: run(f"费用/{n}", parallel=True, broken=("get_device",) if n % 4 == 3 else ()), range(12)))
for spans, answer in results:
    done += "2027" in answer                                  # 任务完成的标准：回答里有保修到期的年份
    spent_in += sum(s.get("input", 0) for s in spans)
    spent_out += sum(s.get("output", 0) for s in spans)
money = cost(spent_in, spent_out)
print(f"12 次一共输入 {spent_in}、输出 {spent_out} 个 token，按每百万 {PRICE['input']} 和 {PRICE['output']} 美元算，共 {money * 100:.3f} 美分")
print(f"按请求算：每次 {money / 12 * 100:.4f} 美分。按成功的任务算（{done} 个）：每个 {money / done * 100:.4f} 美分")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {sum(len(replies) for replies in tape['runs'].values())} 次响应存进 {RECORD.name}")
