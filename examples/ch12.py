"""一个最小的 MCP 服务端和客户端，再加一个最小的 Skills 加载器，都只用标准库。
直接运行：不联网，客户端和服务端在同一个进程里对话，把线上往来的消息打印出来。
加 --serve 运行：变成一个真的 MCP 服务，从标准输入读消息，往标准输出写消息。
协议按 2025-11-25 版写。"""
import json
import os
import sys

VERSION = "2025-11-25"
EMPLOYEES = {"E1001": {"name": "林晓", "team": "B", "type": "正式"}, "E1003": {"name": "赵一", "team": "B", "type": "实习"}}
POLICIES = {
    "资料库权限": "资料库权限分只读和写两级，由资料库负责人审批。实习生只能申请只读权限。D 资料库只对 D 项目组开放。",
    "密码": "账号密码每 90 天更换一次，长度不少于 12 位。连续输错 5 次，账号锁定 30 分钟。",
}
TOOLS = [
    {"name": "search_policy", "description": "按关键词查公司制度，返回相关条文",
     "inputSchema": {"type": "object", "properties": {"query": {"type": "string", "description": "关键词，比如 密码、资料库权限"}}, "required": ["query"]}},
    {"name": "submit_application", "description": "为当前登录的员工提交资料库权限申请，返回申请单号",
     "inputSchema": {"type": "object", "properties": {"library": {"type": "string", "description": "资料库，A、B、C、D 之一"},
                                                       "level": {"type": "string", "enum": ["只读", "写"]}}, "required": ["library", "level"]}},
]


# ---------- 服务端 ----------
def search_policy(session, query=""):
    found = [text for key, text in POLICIES.items() if key in query or query in key]
    return "\n".join(found) if found else f"没有找到和“{query}”有关的制度。可以试试：{'、'.join(POLICIES)}"


def submit_application(session, library="", level=""):
    """规则在服务端再查一遍。客户端、提示词、Skill 里写没写，这里都不指望。"""
    employee = EMPLOYEES[session["employee_id"]]              # 身份来自连接，不来自参数
    if library not in ("A", "B", "C", "D") or level not in ("只读", "写"):
        raise ValueError("参数不对：library 要是 A、B、C、D 之一，level 要是 只读 或 写")
    if employee["type"] == "实习" and level == "写":
        raise ValueError("实习生不能申请写权限")
    if library == "D" and employee["team"] != "D":
        raise ValueError("D 资料库只对 D 项目组开放")
    session["applications"].append((session["employee_id"], library, level))
    return f"已提交，申请单号 AP-{1000 + len(session['applications'])}，等待 {library} 资料库负责人审批"


HANDLERS = {"search_policy": search_policy, "submit_application": submit_application}


def handle(line, session):
    """处理一条 JSON-RPC 消息，返回要回的那一行。通知没有 id，不用回。"""
    message = json.loads(line)
    method, params = message.get("method"), message.get("params") or {}
    if "id" not in message:
        return None
    reply = {"jsonrpc": "2.0", "id": message["id"]}
    if method == "initialize":
        reply["result"] = {"protocolVersion": VERSION, "capabilities": {"tools": {}}, "serverInfo": {"name": "helpdesk", "version": "1.0.0"}}
    elif method == "tools/list":
        reply["result"] = {"tools": TOOLS}
    elif method == "tools/call":
        if params.get("name") not in HANDLERS:               # 协议层面的错：没有这个工具
            reply["error"] = {"code": -32602, "message": f"Unknown tool: {params.get('name')}"}
        else:
            try:
                text, failed = HANDLERS[params["name"]](session, **(params.get("arguments") or {})), False
            except TypeError:                                 # 多传、少传了参数
                text, failed = "参数不对：这个工具只接受 " + "、".join(TOOLS[list(HANDLERS).index(params["name"])]["inputSchema"]["properties"]), True
            except ValueError as error:                       # 工具执行的错：放在结果里，标上 isError，模型能看到
                text, failed = str(error), True
            reply["result"] = {"content": [{"type": "text", "text": text}], "isError": failed}
    else:
        reply["error"] = {"code": -32601, "message": f"Method not found: {method}"}
    return json.dumps(reply, ensure_ascii=False)


def serve():
    """标准输入输出上的 MCP 服务：一行一条消息。标准输出只能写协议消息，日志写到标准错误。"""
    session = {"employee_id": os.environ.get("MCP_EMPLOYEE", "E1001"), "applications": []}
    sys.stdin.reconfigure(encoding="utf8")
    sys.stdout.reconfigure(encoding="utf8", newline="\n")
    for line in sys.stdin:
        if line.strip():
            reply = handle(line, session)
            if reply:
                print(reply, flush=True)


# ---------- 客户端 ----------
class Client:
    def __init__(self, send, show=False):
        """send(一行消息) 把消息交给服务端，返回服务端回的那一行（通知返回 None）。"""
        self.send, self.show, self.next_id = send, show, 0

    def request(self, method, params=None):
        self.next_id += 1
        line = json.dumps({"jsonrpc": "2.0", "id": self.next_id, "method": method, **({"params": params} if params else {})}, ensure_ascii=False)
        reply = self.send(line)
        if self.show:
            print("→", line if len(line) < 150 else line[:150] + " …")
            print("←", reply if len(reply) < 150 else reply[:150] + " …")
        return json.loads(reply)

    def connect(self):
        self.request("initialize", {"protocolVersion": VERSION, "capabilities": {}, "clientInfo": {"name": "course-client", "version": "1.0.0"}})
        self.send(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}))
        self.tools = self.request("tools/list")["result"]["tools"]
        return self

    def openai_tools(self):
        """把 MCP 的工具说明换成模型接口要的格式。只是字段换了个名字。"""
        return [{"type": "function", "function": {"name": t["name"], "description": t["description"], "parameters": t["inputSchema"]}} for t in self.tools]

    def call(self, name, arguments):
        reply = self.request("tools/call", {"name": name, "arguments": arguments})
        if "error" in reply:
            return f"调用失败：{reply['error']['message']}", True
        return reply["result"]["content"][0]["text"], reply["result"]["isError"]


# ---------- Skills ----------
SKILLS = {
    "apply-access": """---
name: apply-access
description: 办理资料库权限申请。员工明确要申请或升级某个资料库的只读或写权限时使用。
---

# 办理资料库权限申请

1. 确认两件事：哪个资料库（A、B、C、D），要只读还是写。缺任何一项，先问员工，不要猜。
2. 调用 search_policy 查“资料库权限”，把和这次申请有关的规定告诉员工。
3. 实习生不能申请写权限。遇到这种情况直接说明，不要提交。
4. 调用 submit_application 提交。工号不用填，系统会用当前登录的员工。
5. 把返回的申请单号和下一步（等资料库负责人审批）告诉员工。提交失败时，原样转述失败原因。

不要说“已开通”。提交之后只是进入审批。
""",
    "report-fault": """---
name: report-fault
description: 处理设备和系统故障报修。员工说电脑、打印机、网络、投屏或某个系统打不开、用不了时使用。
---

# 故障报修

1. 问清三件事：什么设备或系统，什么现象，从什么时候开始。
2. 先给一条员工自己能试的办法（重启、换网络、重新登录）。
3. 仍然不行，告诉员工到服务台提交报修单，写上资产编号和现象。
4. 涉及数据丢失或者多人同时受影响的，提醒员工在报修单上勾选“紧急”。

不要替员工判断硬件是否损坏。
""",
    "reset-password": """---
name: reset-password
description: 指导员工重置或修改账号密码。员工说忘记密码、密码过期、账号被锁时使用。
---

# 重置密码

1. 调用 search_policy 查“密码”，告诉员工密码的长度和更换周期要求。
2. 账号被锁的，说明锁定多久自动解除。
3. 忘记密码的，引导员工到自助门户用手机验证码重置。
4. 任何情况下都不要让员工把密码发给你，也不要替员工设置密码。
""",
}


def parse_skill(text):
    """SKILL.md 开头两行 --- 之间是说明信息，后面是正文。"""
    _, front, body = text.split("---\n", 2)
    meta = dict(line.split(": ", 1) for line in front.strip().splitlines())
    return meta, body.strip()


def catalog(skills):
    """启动时只把每个 Skill 的名字和一句说明放进提示词。"""
    return "\n".join("- {name}：{description}".format(**parse_skill(text)[0]) for text in skills.values())


def load_skill(skills, name):
    """模型判断要用哪个 Skill 之后，再把那一个的正文读进来。"""
    return parse_skill(skills[name])[1] if name in skills else f"没有叫 {name} 的 Skill"


if __name__ == "__main__":
    if "--serve" in sys.argv:
        serve()
        sys.exit()

    session = {"employee_id": "E1003", "applications": []}        # 这条连接登录的是实习生赵一
    client = Client(lambda line: handle(line, session), show=True)
    print("一　连接：握手，再问服务端有哪些工具")
    client.connect()
    print(f"发现 {len(client.tools)} 个工具：{'、'.join(t['name'] for t in client.tools)}")

    print("\n二　调用工具")
    client.show = False
    for name, arguments in (("search_policy", {"query": "密码"}), ("submit_application", {"library": "C", "level": "只读"}),
                            ("delete_everything", {})):
        text, failed = client.call(name, arguments)
        print(f"{name}({json.dumps(arguments, ensure_ascii=False)})　{'失败' if failed else '成功'}：{text}")

    print("\n三　不经过模型，也不看任何 Skill，直接向服务端发调用")
    for arguments in ({"library": "C", "level": "写"}, {"library": "D", "level": "只读"}, {"library": "C", "level": "写", "employee_id": "E1001"}):
        text, failed = client.call("submit_application", arguments)
        print(f"submit_application({json.dumps(arguments, ensure_ascii=False)})　{'失败' if failed else '成功'}：{text}")
    print(f"服务端实际记下的申请：{session['applications']}")

    print("\n四　Skills：启动时放进提示词的只有目录")
    full = "\n\n".join(SKILLS.values())
    print(catalog(SKILLS))
    print(f"目录 {len(catalog(SKILLS))} 个字，三个 Skill 的全文 {len(full)} 个字")
    print(f"用到 apply-access 时再读它的正文，{len(load_skill(SKILLS, 'apply-access'))} 个字")
