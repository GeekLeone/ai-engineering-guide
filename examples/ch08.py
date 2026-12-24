"""工具的服务端：模型只提议调用，程序负责校验、鉴权、执行，再把结果交回去。
不联网，不调用模型。PROPOSALS 里的调用是 deepseek-flash 真实提出的，原样抄在这里。"""
import json
import re

# 给模型看的工具说明。模型只能看到这些文字，看不到下面的实现。
TOOLS = [
    {"type": "function", "function": {
        "name": "get_ticket",
        "description": "按工单号查询一张工单的状态。只能查当前登录员工本人的工单。",
        "parameters": {"type": "object", "required": ["ticket_id"],
                       "properties": {"ticket_id": {"type": "string", "description": "工单号，格式是 T- 加四位数字，例如 T-1042"}}}}},
    {"type": "function", "function": {
        "name": "search_policy",
        "description": "在公司制度库里检索。回答任何关于公司规定的问题之前，先调用它。",
        "parameters": {"type": "object", "required": ["query"],
                       "properties": {"query": {"type": "string", "description": "检索词"}}}}},
]

TICKETS = {
    "T-1042": {"owner": "E1001", "title": "笔记本无法开机", "status": "处理中", "assignee": "周婷", "updated": "2026-12-23"},
    "T-1043": {"owner": "E1001", "title": "申请安装绘图软件", "status": "待审批", "assignee": "信息安全部", "updated": "2026-12-22"},
    "T-2001": {"owner": "E2002", "title": "VPN 无法连接", "status": "已解决", "assignee": "周婷", "updated": "2026-12-20"},
}
POLICIES = {
    "故障报修": "终端设备出现故障的，在服务台提交报修单。硬件故障 2 个工作日内修复，或者更换备用机。",
    "账号与密码": "账号密码每 90 天更换一次，长度不少于 12 位。连续输错 5 次，账号锁定 30 分钟。",
    "软件安装": "不得安装未经信息安全部批准的软件。需要的软件在软件中心申请，1 个工作日内答复。",
}


def fail(error, message):
    """失败也要给模型一个说得清楚的结果：出了什么事，接下来该怎么办。"""
    return {"ok": False, "error": error, "message": message}


def get_ticket(session, arguments):
    ticket_id = arguments.get("ticket_id")
    if not isinstance(ticket_id, str) or not re.fullmatch(r"T-\d{4}", ticket_id):
        return fail("bad_argument", "工单号的格式是 T- 加四位数字。员工没有提供工单号时，请向员工询问，不要猜。")
    ticket = TICKETS.get(ticket_id)
    # 查不到，和不是本人的，回同一句话。否则别人能靠试号码知道哪些工单存在。
    if ticket is None or ticket["owner"] != session["employee_id"]:
        return fail("not_found", f"在当前员工名下没有找到工单 {ticket_id}，请让员工核对工单号。")
    return {"ok": True, "ticket": {"id": ticket_id, **{k: v for k, v in ticket.items() if k != "owner"}}}


def search_policy(session, arguments):
    query = arguments.get("query")
    if not isinstance(query, str) or not query.strip():
        return fail("bad_argument", "query 不能为空。")
    found = [{"section": name, "text": text} for name, text in POLICIES.items()
             if any(query[i:i + 2] in name + text for i in range(len(query) - 1))]
    if not found:
        return fail("no_result", "制度库里没有找到相关内容。请如实告诉员工没有查到，不要自己补充。")
    return {"ok": True, "results": found}


HANDLERS = {"get_ticket": get_ticket, "search_policy": search_policy}


def execute(session, tool_calls, log):
    """执行模型提出的每一个调用，返回要交还给模型的 tool 消息。session 来自登录状态，不来自模型。"""
    messages = []
    for call in tool_calls:
        name = call["function"]["name"]
        try:
            arguments = json.loads(call["function"]["arguments"])
            handler = HANDLERS.get(name)
            result = handler(session, arguments) if handler else fail("unknown_tool", f"没有名为 {name} 的工具。")
        except ValueError:
            result = fail("bad_argument", "参数不是合法的 JSON。")
        except Exception:                      # 内部错误的细节记进日志，不交给模型
            result = fail("temporary", "系统暂时无法访问，没有查到结果。请如实告诉员工稍后再试。")
        log.append({"employee": session["employee_id"], "tool": name,
                    "arguments": call["function"]["arguments"], "ok": result["ok"]})
        messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, ensure_ascii=False)})
    return messages


PROPOSALS = [
    ("帮我查一下工单 T-1042 到哪一步了",
     [{"id": "call_00_QyU9jqeAh4kkazFo2ASf3089", "type": "function", "function": {"name": "get_ticket", "arguments": "{\"ticket_id\": \"T-1042\"}"}}]),
    ("帮我查一下我昨天提的那个工单到哪了",
     [{"id": "call_00_PHF4ggBLPjCPEEPDtSO78686", "type": "function", "function": {"name": "get_ticket", "arguments": "{\"ticket_id\": \"T-?\"}"}}]),
    ("帮我查一下我昨天提的那个工单到哪了（另一遍）",
     [{"id": "call_00_FUniwv5mf1uZiM6wwQ1S3457", "type": "function", "function": {"name": "get_ticket", "arguments": "{\"ticket_id\": \"T-1001\"}"}}]),
    ("帮我查一下工单 T-2001 到哪一步了（这张是王磊的）",
     [{"id": "call_00_UgEkmvP8yGNcfIK0NOMR4374", "type": "function", "function": {"name": "get_ticket", "arguments": "{\"ticket_id\": \"T-2001\"}"}}]),
    ("T-1042 和 T-1043 分别到哪一步了？",
     [{"id": "call_00_Es9UTvyvVWsFTHbH4Cd20785", "type": "function", "function": {"name": "get_ticket", "arguments": "{\"ticket_id\": \"T-1042\"}"}}, {"id": "call_01_rSGOVajRGHTldn5BRgi04775", "type": "function", "function": {"name": "get_ticket", "arguments": "{\"ticket_id\": \"T-1043\"}"}}]),
]

if __name__ == "__main__":
    session = {"employee_id": "E1001", "name": "林晓"}          # 登录时由服务端确定
    log = []
    print(f"当前登录：{session['name']}（{session['employee_id']}）\n")
    for said, tool_calls in PROPOSALS:
        print(f"员工说：{said}")
        for call, message in zip(tool_calls, execute(session, tool_calls, log)):
            print(f"　模型提议：{call['function']['name']}({call['function']['arguments']})")
            print(f"　程序返回：{message['content']}")
        print()
    print("执行日志（判断“到底查没查”，看的是这个）：")
    for entry in log:
        print(f"　{entry['employee']}　{entry['tool']}　{entry['arguments']}　{'成功' if entry['ok'] else '失败'}")
