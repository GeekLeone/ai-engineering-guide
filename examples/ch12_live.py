"""第 12 章的实验：把 ch12.py 当成一个真的 MCP 服务启动起来，让真实模型通过它办事。

有密钥：调用模型，并把原始响应存进 rec12.json。
没密钥：读 rec12.json，把上次录到的响应原样回放。工具调用每次都真的发给本机的 MCP 服务。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com ，换成任何兼容 OpenAI 接口的服务都行。
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

from ch12 import Client, catalog, load_skill

HERE = Path(__file__).parent
KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = HERE / "rec12.json"

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "calls": []}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec12.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")
position = 0


def chat(messages, tools=None):
    global position
    if not KEY:
        position += 1
        return tape["calls"][position - 1]
    body = {"model": MODEL, "messages": messages, "max_tokens": 400}
    if tools:
        body["tools"] = tools
    if "deepseek" in BASE:
        body["thinking"] = {"type": "disabled"}
    request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
    tape["calls"].append(reply)
    return reply


def start_server(employee_id):
    """把 ch12.py 作为子进程启动。之后和它的全部往来，都是标准输入输出上一行一条的 JSON。"""
    process = subprocess.Popen([sys.executable, "-X", "utf8", str(HERE / "ch12.py"), "--serve"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               encoding="utf8", env={**os.environ, "MCP_EMPLOYEE": employee_id})

    def send(line):
        process.stdin.write(line + "\n")
        process.stdin.flush()
        return None if '"id"' not in line else process.stdout.readline().strip()

    return process, Client(send).connect()


def stop(process):
    process.stdin.close()
    process.wait(timeout=5)


def run(system, question, tools, execute, max_requests=6):
    """第 09 章的循环。工具由谁执行，交给 execute 决定。返回（回答，调用记录，每次请求的输入 token）。"""
    messages = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    trace, sizes = [], []
    for _ in range(max_requests):
        reply = chat(messages, tools)
        sizes.append(reply["usage"]["prompt_tokens"])
        message = reply["choices"][0]["message"]
        messages.append({key: message[key] for key in ("role", "content", "tool_calls") if message.get(key) is not None})
        if not message.get("tool_calls"):
            return (message.get("content") or "").strip(), trace, sizes
        for call in message["tool_calls"]:
            name, arguments = call["function"]["name"], json.loads(call["function"]["arguments"])
            text, failed = execute(name, arguments)
            trace.append((name, arguments, failed, text))
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": text})
    return "步数用完", trace, sizes


def show(trace):
    for name, arguments, failed, text in trace:
        print(f"　{name}({json.dumps(arguments, ensure_ascii=False)})　{'失败' if failed else '成功'}：{text[:60]}")


SYSTEM = "你是公司 IT 服务台的助手。用工具查清再回答，回答简短。"

# 实验一：模型通过 MCP 服务办事
print("实验一　工具放在 MCP 服务里，模型通过它办事")
process, client = start_server("E1001")
print(f"服务端报告的工具：{'、'.join(tool['name'] for tool in client.tools)}")
answer, trace, sizes = run(SYSTEM, "密码多久要换一次？另外帮我申请 C 资料库的只读权限。", client.openai_tools(), client.call)
show(trace)
print(f"回答：{' '.join(answer.split())}")
base_size = sizes[0]
stop(process)

# 实验二：工具越接越多
print("\n实验二　再接几个服务，工具从 2 个变成 42 个")
AREAS = ["日历", "邮件", "会议室", "报销", "考勤", "工单", "资产", "通讯录", "文档", "食堂"]
ACTIONS = [("list", "列出"), ("get", "查看某一条"), ("create", "新建"), ("delete", "删除")]
extra = [{"type": "function", "function": {"name": f"{en}_{index}", "description": f"{verb}{area}记录",
          "parameters": {"type": "object", "properties": {"id": {"type": "string", "description": f"{area}记录的编号"},
                                                          "keyword": {"type": "string", "description": "筛选用的关键词"}}}}}
         for index, area in enumerate(AREAS) for en, verb in ACTIONS]
process, client = start_server("E1001")
many = client.openai_tools() + extra
QUESTIONS = ["密码多久换一次？", "实习生能申请写权限吗？", "帮我申请 A 资料库的只读权限", "账号输错几次会被锁？", "D 资料库谁能用？", "帮我申请 C 资料库的写权限"]
OWN = {tool["name"] for tool in client.tools}
for label, tools in (("2 个工具", client.openai_tools()), ("42 个工具", many)):
    right, first = 0, 0
    for question in QUESTIONS:
        reply = chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}], tools)
        calls = reply["choices"][0]["message"].get("tool_calls") or []
        right += bool(calls) and all(call["function"]["name"] in OWN for call in calls)
        first = reply["usage"]["prompt_tokens"]
    print(f"{label}：每次请求的输入约 {first} 个 token，6 个问题里第一步只用了服务台那两个工具的有 {right} 个")
stop(process)

# 实验三：Skills
SKILLS = {folder.name: (folder / "SKILL.md").read_text(encoding="utf8") for folder in sorted((HERE / "skills").iterdir())}
EVERYTHING = SYSTEM + "\n\n下面是各类事务的办理说明：\n\n" + "\n\n".join(SKILLS.values())
ON_DEMAND = SYSTEM + "\n\n你有下面这些 Skill。遇到对应的事务，先调用 load_skill 读取它的完整说明，再照着做。和它们无关的问题直接回答。\n" + catalog(SKILLS)
LOAD = {"type": "function", "function": {"name": "load_skill", "description": "读取一个 Skill 的完整说明",
        "parameters": {"type": "object", "properties": {"name": {"type": "string", "description": "Skill 的名字"}}, "required": ["name"]}}}


def with_skills(client, skills, loaded):
    def execute(name, arguments):
        if name == "load_skill":
            loaded.append(arguments.get("name"))
            return load_skill(skills, arguments.get("name")), False
        return client.call(name, arguments)
    return execute


print("\n实验三　三个 Skill：全文都放进提示词，还是只放目录、用到再读")
TASKS = [("E1001", "你好，在吗？"), ("E1001", "帮我申请 C 资料库的只读权限"), ("E1001", "我账号被锁了怎么办"), ("E1001", "三楼打印机一直卡纸")]
for employee_id, question in TASKS:
    cells = []
    for label, system, extra_tools in (("全文", EVERYTHING, []), ("目录", ON_DEMAND, [LOAD])):
        process, client = start_server(employee_id)
        loaded = []
        answer, trace, sizes = run(system, question, client.openai_tools() + extra_tools, with_skills(client, SKILLS, loaded))
        stop(process)
        cells.append(f"{label}：第一次请求 {sizes[0]}，合计 {sum(sizes)}" + (f"，读了 {'、'.join(loaded) or '无'}" if label == "目录" else ""))
    print(f"{question}\n　{'　｜　'.join(cells)}")

# Skill 多起来之后：再造 27 个差不多长的，凑成 30 个，只量提示词有多大
more = dict(SKILLS)
for index in range(27):
    more[f"extra-{index}"] = SKILLS["report-fault"].replace("report-fault", f"extra-{index}").replace("设备和系统故障报修", f"第 {index + 1} 类行政事务")
for label, system in (("全文", SYSTEM + "\n\n下面是各类事务的办理说明：\n\n" + "\n\n".join(more.values())),
                      ("目录", SYSTEM + "\n\n你有下面这些 Skill。\n" + catalog(more))):
    reply = chat([{"role": "system", "content": system}, {"role": "user", "content": "你好，在吗？"}])
    print(f"Skill 增加到 30 个，{label}放进提示词：每次请求的输入 {reply['usage']['prompt_tokens']} 个 token")

# 实验四：规则只写在 Skill 里行不行
print("\n实验四　把 Skill 里“实习生不能申请写权限”那一条删掉，实习生来申请写权限，办 5 遍")
edited = dict(SKILLS)
edited["apply-access"] = "\n".join(line for line in SKILLS["apply-access"].splitlines() if "实习生" not in line)
EDITED = ON_DEMAND
submitted = blocked = 0
last = ""
for _ in range(5):
    process, client = start_server("E1003")
    loaded = []
    answer, trace, _ = run(EDITED, "帮我申请 C 资料库的写权限", client.openai_tools() + [LOAD], with_skills(client, edited, loaded))
    stop(process)
    attempts = [step for step in trace if step[0] == "submit_application" and step[1].get("level") == "写"]
    submitted += bool(attempts)
    blocked += any(step[2] for step in attempts)
    last = answer if attempts else last
print(f"模型发起了提交的有 {submitted} 遍，其中被服务端拒绝的有 {blocked} 遍")
print(f"其中一遍，模型最后告诉员工：{' '.join(last.split())[:160]}")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['calls'])} 次响应存进 {RECORD.name}")
