"""不用框架，手写一个会自己停下来的 Agent 循环。不联网，不调用模型。
“模型”这个角色由几个写死的函数来扮演：一个按真实模型的录制轨迹走，另外三个各带一种故障。"""
import json
import re

SYSTEM = "你是公司 IT 服务台的助手，可以帮员工查询工单进度和公司制度。回答要有依据。"
TICKETS = {
    "T-1042": {"owner": "E1001", "title": "笔记本无法开机", "status": "处理中", "assignee": "周婷", "created": "2026-12-21", "updated": "2026-12-23"},
    "T-1043": {"owner": "E1001", "title": "申请安装绘图软件", "status": "待审批", "assignee": "信息安全部", "created": "2026-12-22", "updated": "2026-12-22"},
}
POLICIES = {"办公设备管理规定 > 故障报修": "终端设备出现故障的，在服务台提交报修单。硬件故障 2 个工作日内修复，或者更换备用机。"}


def list_my_tickets(session, arguments):
    mine = [{"id": key, "title": t["title"], "status": t["status"]} for key, t in TICKETS.items() if t["owner"] == session["employee_id"]]
    return {"ok": True, "tickets": mine}


def get_ticket(session, arguments):
    ticket = TICKETS.get(arguments.get("ticket_id"))
    if ticket is None or ticket["owner"] != session["employee_id"]:
        return {"ok": False, "error": "not_found", "message": "在当前员工名下没有找到这张工单。"}
    return {"ok": True, "ticket": {"id": arguments["ticket_id"], **{k: v for k, v in ticket.items() if k != "owner"}}}


def search_policy(session, arguments):
    query = str(arguments.get("query", ""))
    found = [{"section": name, "text": text} for name, text in POLICIES.items()
             if any(query[i:i + 2] in name + text for i in range(len(query) - 1))]
    return {"ok": True, "results": found} if found else {"ok": False, "error": "no_result", "message": "没有找到相关内容。"}


TOOLS = {"list_my_tickets": list_my_tickets, "get_ticket": get_ticket, "search_policy": search_policy}
STOP = "停止调用工具。根据上面已经查到的结果回答员工；没有查到的部分，如实说没有查到，不要补充。"
FALLBACK = "这个问题我没能处理好，已转给服务台的同事，稍后回复你。"
WHY = {"duplicate": "重复，没有执行", "no_result": "没查到", "not_found": "没查到", "unknown_tool": "没有这个工具"}


def grounded(answer, facts):
    """回答里提到的每个工单号，都得是这一轮真的查到过的。没查过就谈论它，说明是编的。"""
    return all(ticket_id in facts for ticket_id in re.findall(r"T-\d{4}", answer))


def run(decide, session, question, tools=TOOLS, max_requests=8, patience=3):
    """循环：模型决定 → 程序执行 → 把结果交回去 → 模型再决定。返回（怎么结束的，给员工的话，执行记录）。

    decide(messages, allow_tools) 扮演模型，返回一条 assistant 消息。
    max_requests　最多向模型请求几次。
    patience　　　连续几次调用都没带回新东西，就认为没有进展。
    """
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": question}]
    trace, seen_calls, seen_results, facts, stale = [], set(), set(), "", 0

    def wrap_up(reason):
        """不再给工具，让模型用手头的结果收尾。收尾的话也要过依据检查。"""
        messages.append({"role": "user", "content": STOP})
        answer = decide(messages, False).get("content") or ""
        return reason, answer if grounded(answer, facts) else FALLBACK, trace

    for _ in range(max_requests):
        message = decide(messages, True)
        messages.append(message)
        calls = message.get("tool_calls") or []
        if not calls:                                         # 模型不再提出调用，认为自己答完了
            answer = message.get("content") or ""
            if grounded(answer, facts):
                return "完成", answer, trace
            return "回答没有依据", FALLBACK, trace
        for call in calls:
            name, raw = call["function"]["name"], call["function"]["arguments"]
            if (name, raw) in seen_calls:                     # 一模一样的调用，不再执行
                result = {"ok": False, "error": "duplicate", "message": "这个调用刚才已经执行过，结果不会变。不要重复。"}
            else:
                seen_calls.add((name, raw))
                handler = tools.get(name)
                result = handler(session, json.loads(raw)) if handler else {"ok": False, "error": "unknown_tool", "message": "没有这个工具。"}
            content = json.dumps(result, ensure_ascii=False)
            fresh = result["ok"] and content not in seen_results  # 成功，而且内容以前没见过，才算有进展
            if fresh:
                seen_results.add(content)
                facts += content
            stale = 0 if fresh else stale + 1
            outcome = "有新内容" if fresh else WHY.get(result.get("error"), "内容和之前一样")
            trace.append(f"{name}({raw})　{outcome}")
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": content})
        if stale >= patience:
            return wrap_up("没有进展")
    return wrap_up("步数用完")


def script(*steps):
    """把一串写好的动作变成一个 decide 函数，用来扮演模型。"""
    queue = list(steps)

    def decide(messages, allow_tools):
        if not allow_tools:
            return {"role": "assistant", "content": "我先把已经查到的告诉你，其余的这次没能查到。"}
        step = queue.pop(0) if len(queue) > 1 else queue[0]   # 最后一个动作一直重复下去
        if isinstance(step, str):
            return {"role": "assistant", "content": step}
        calls = [{"id": f"call_{len(messages)}_{i}", "type": "function",
                  "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)}}
                 for i, (name, arguments) in enumerate(step)]
        return {"role": "assistant", "content": "", "tool_calls": calls}
    return decide


# 这一条是 deepseek-flash 真实走出来的轨迹：三次调用，然后回答
REAL = [
    [('search_policy', {'query': '笔记本报修 维修时限 修复时间'}), ('list_my_tickets', {})],
    [('get_ticket', {'ticket_id': 'T-1042'})],
    '以下是您的查询结果：\n\n**制度规定（依据《办公设备管理规定 > 故障报修》）：**\n> 终端设备出现故障的，在服务台提交报修单。硬件故障 **2 个工作日内**修复，或者更换备用机。\n\n**您的工单 T-1042「笔记本无法开机」：**\n| 项目 | 内容 |\n|---|---|\n| 状态 | 处理中 |\n| 处理人 | 周婷 |\n| 提交日期 | 2026-12-21 |\n| 最近更新 | 2026-12-23 |\n\n**进度说明：**\n按 2 个工作日的时限，您的工单从 12-21（周一）提交，正常应在 12-23（周三）前修复或提供备用机。今天已是 12-24（周四），工单仍为「处理中」且在 12-23 有更新，**已超出规定时限**。\n\n**建议：**\n1. 您可以联系处理人周婷，确认当前维修进度，以及是否可以先申请一台**备用机**（制度明确写了「或者更换备用机」）；\n2. 如果联系不上或迟迟没有进展，可以请服务台按超时工单升级处理。\n\n需要我帮您把这个情况整理成催办说明，或查询备用机申请的相关流程吗？',
]


def never_found(messages, allow_tools):
    """扮演一个不死心的模型：每次换一个词再查，而制度库里根本没有这条规定。"""
    if not allow_tools:
        return {"role": "assistant", "content": "我换了几个词都没有查到相关规定，没法给你一个有依据的答复。"}
    return script([("search_policy", {"query": f"差旅标准 说法{len(messages)}"})])(messages, True)


def broken_pages(session, arguments):
    """一个有毛病的工具：不管翻到第几页，返回的都是同样两条，还总说后面还有。"""
    return {"ok": True, "tickets": list_my_tickets(session, {})["tickets"], "has_more": True}


if __name__ == "__main__":
    session = {"employee_id": "E1001", "name": "林晓"}
    question = "我的笔记本开不了机，报修好几天了还没修好。按规定应该多久修好？现在到哪一步了？"
    cases = [
        ("正常（真实模型的轨迹）", script(*REAL), {}),
        ("故障一　反复发起同一个调用", script([("get_ticket", {"ticket_id": "T-1042"})]), {}),
        ("故障二　换着词查，一直查不到", never_found, {}),
        ("故障三　没查就宣布完成", script("T-1042 已经修好了，按规定 1 个工作日内就会处理完。"), {}),
        ("故障四　工具有毛病，永远有下一页", script(*[[("list_my_tickets", {"page": page})] for page in range(1, 50)]), {"tools": {**TOOLS, "list_my_tickets": broken_pages}}),
        ("步数给得太少", script(*REAL), {"max_requests": 2}),
    ]
    for number, (name, decide, options) in enumerate(cases):
        status, answer, trace = run(decide, session, question, **options)
        print(f"{chr(10) if number else ''}{name}\n　结束方式：{status}　工具调用 {len(trace)} 次")
        for line in trace:
            print(f"　　{line}")
        print(f"　给员工的话：{' '.join(answer.split())[:70]}{'……' if len(' '.join(answer.split())) > 70 else ''}")
