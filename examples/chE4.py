"""模型网关：给租户分额度、按任务选模型、管住超时、服务商出故障时切到备用，以及换了模型之后工具调用还对不对。
不联网，不调用模型。SAMPLES 是两个模型的真实输出，由 chE4_live.py 录下后抄在这里。"""
import json
import re

# ---- 换模型之后，工具调用还对不对 ----
MODELS = ["deepseek-flash", "deepseek-v4-pro"]
SYSTEM = "你是公司 IT 服务台的助手，用工具替员工提交工单。今天是 2026-12-25，星期五。"
TOOL = {"type": "function", "function": {"name": "create_ticket", "description": "提交一张 IT 工单", "parameters": {
    "type": "object", "required": ["title", "priority"], "additionalProperties": False, "properties": {
        "title": {"type": "string", "description": "一句话说明要办的事"},
        "priority": {"type": "string", "enum": ["低", "中", "高"]},
        "due_date": {"type": "string", "description": "最晚完成日期，格式 YYYY-MM-DD"},
        "quantity": {"type": "integer", "description": "数量，没有就不填"},
        "notify": {"type": "array", "items": {"type": "string"}, "description": "要抄送的人的工号，例如 E1001"}}}}}
# 10 句话，和每句话里能确定的字段。没写的字段不检查。
CASES = [
    ("帮我报修会议室 3 的投影仪，很急，明天之前要修好。", {"priority": "高", "due_date": "2026-12-26"}),
    ("申请 3 台显示器，下周五前到，抄送 E1002 和 E1003。", {"quantity": 3, "due_date": "2027-01-01", "notify": ["E1002", "E1003"]}),
    ("打印机没墨了，不急。", {"priority": "低"}),
    ("给新同事申请两台笔记本，优先级高，12 月 31 号前要。", {"priority": "高", "quantity": 2, "due_date": "2026-12-31"}),
    ("VPN 连不上，帮我提个单，抄送我主管 E1002。", {"notify": ["E1002"]}),
    ("需要十个鼠标，月底前到。", {"quantity": 10, "due_date": "2026-12-31"}),
    ("机房空调报警了，立刻处理！", {"priority": "高"}),
    ("申请一个显示器支架，什么时候都行。", {"priority": "低", "quantity": 1}),
    ("会议室 5 的话筒坏了，后天要开全员大会，帮我提单。", {"due_date": "2026-12-27"}),
    ("订 5 个键盘，下周一前到，抄送 E1003。", {"quantity": 5, "due_date": "2026-12-28", "notify": ["E1003"]}),
]
SCHEMA = TOOL["function"]["parameters"]


def check(arguments):
    """按工具定义校验一次调用的参数。arguments 可以是模型给的 JSON 字符串，也可以是已经解析好的字典。
    返回（解析出的字典，问题列表）。"""
    if isinstance(arguments, str):
        try:
            arguments = json.loads(arguments)
        except ValueError:
            return {}, ["不是合法的 JSON：" + arguments[:30]]
    problems = [f"缺少必填字段：{field}" for field in SCHEMA["required"] if field not in arguments]
    for field, value in arguments.items():
        rule = SCHEMA["properties"].get(field)
        if rule is None:
            problems.append(f"多出字段：{field}")
        elif rule["type"] == "integer" and (isinstance(value, bool) or not isinstance(value, int)):
            problems.append(f"数量不是整数：{value!r}")
        elif rule["type"] == "string" and not isinstance(value, str):
            problems.append(f"类型不对：{field}")
        elif "enum" in rule and value not in rule["enum"]:
            problems.append(f"优先级不在可选值里：{value!r}")
        elif field == "due_date" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            problems.append(f"日期格式不对：{value!r}")
        elif field == "notify" and not (isinstance(value, list) and all(isinstance(item, str) and re.fullmatch(r"E\d{4}", item) for item in value)):
            problems.append(f"抄送不是工号列表：{value!r}")
    return arguments, problems


PRIORITY = {"紧急": "高", "urgent": "高", "high": "高", "medium": "中", "normal": "中", "普通": "中", "low": "低", "不急": "低"}


def normalize(arguments):
    """网关在校验之前做的整理：只做不会改变意思的转换。整理不了的原样留着，交给校验去拦。"""
    data, _ = check(arguments)
    fixed = dict(data)
    quantity = fixed.get("quantity")
    if isinstance(quantity, str) and quantity.strip().isdigit():
        fixed["quantity"] = int(quantity)
    elif isinstance(quantity, float) and quantity.is_integer():
        fixed["quantity"] = int(quantity)
    if isinstance(fixed.get("priority"), str):
        fixed["priority"] = PRIORITY.get(fixed["priority"].strip().lower(), fixed["priority"].strip())
    if isinstance(fixed.get("due_date"), str):
        found = re.fullmatch(r"(\d{4})[/.年-](\d{1,2})[/.月-](\d{1,2})日?", fixed["due_date"].strip())
        if found:
            fixed["due_date"] = "{}-{:02d}-{:02d}".format(found.group(1), int(found.group(2)), int(found.group(3)))
    if isinstance(fixed.get("notify"), str):
        fixed["notify"] = re.findall(r"E\d{4}", fixed["notify"])
    return {key: value for key, value in fixed.items() if value not in (None, "", [])}


def to_common(reply):
    """两家服务商返回工具调用的形状不一样，网关把它们转成同一种：[{"name": 工具名, "arguments": 字典}]。
    OpenAI 兼容的接口：choices[0].message.tool_calls，参数是一段 JSON 字符串。
    Anthropic 的接口：content 里类型为 tool_use 的块，参数已经是对象。"""
    if "choices" in reply:
        return [{"name": call["function"]["name"], "arguments": json.loads(call["function"]["arguments"])}
                for call in reply["choices"][0]["message"].get("tool_calls") or []]
    return [{"name": block["name"], "arguments": block["input"]} for block in reply.get("content", []) if block.get("type") == "tool_use"]


# ---- 额度：每个租户一个令牌桶 ----
class Bucket:
    """令牌桶：每秒补进 rate 个令牌，最多攒 capacity 个。来一个请求取一个，取不到就拒绝。"""

    def __init__(self, per_minute, capacity):
        self.rate, self.capacity, self.tokens, self.at = per_minute / 60, capacity, capacity, 0.0

    def take(self, now):
        self.tokens = min(self.capacity, self.tokens + (now - self.at) * self.rate)
        self.at = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


def one_minute():
    """一分钟里三个租户的请求：服务台每秒 1 个；市场部的批量任务在前 20 秒里发 300 个；研发每 6 秒 1 个。"""
    arrivals = [(float(second), "服务台") for second in range(60)] + [(index / 15, "市场部") for index in range(300)] + [(float(second), "研发") for second in range(0, 60, 6)]
    return sorted(arrivals)


def admit(arrivals, quotas=None, shared=120):
    """quotas 不给：所有人共用服务商给的每分钟 shared 次，先到先得。给了：每个租户先过自己的令牌桶。返回每个租户放行了几个。"""
    passed, used = {}, 0
    buckets = {tenant: Bucket(*quota) for tenant, quota in (quotas or {}).items()}
    for now, tenant in arrivals:
        if used < shared and (not quotas or buckets[tenant].take(now)):
            used += 1
            passed[tenant] = passed.get(tenant, 0) + 1
    return passed


# ---- 路由：按任务选模型 ----
PRICE = {"deepseek-flash": (0.3, 1.2), "deepseek-v4-pro": (1.32, 3.96)}      # 美元每百万 token：（输入，输出）
ROUTES = {"分类": "deepseek-flash", "提取": "deepseek-flash", "问答": "deepseek-flash", "多步办理": "deepseek-v4-pro", "写报告": "deepseek-v4-pro"}
# 设定的一天：（任务，次数，每次输入 token，每次输出 token）
DAY = [("分类", 3000, 800, 20), ("提取", 2000, 1500, 150), ("问答", 2000, 2500, 400), ("多步办理", 2000, 5000, 600), ("写报告", 1000, 2000, 1200)]


def daily_cost(choose):
    """choose(任务) 返回用哪个模型。返回这一天的费用，美元。"""
    return sum(count * (tokens_in * PRICE[choose(task)][0] + tokens_out * PRICE[choose(task)][1]) / 1e6 for task, count, tokens_in, tokens_out in DAY)


# ---- 超时预算 ----
def timeline(budget, per_try, tries, waits, floor=0.0):
    """服务商一直不回。budget 是用户这次请求总共能等多久；不给预算就填 None。返回每一步发生的时刻和最后的结局。"""
    clock, steps = 0.0, []
    for number in range(tries):
        limit = per_try if budget is None else min(per_try, budget - clock)
        if budget is not None and limit < floor:
            steps.append(f"{clock:.1f} 秒：剩下的时间不够再试一次，放弃")
            break
        steps.append(f"{clock:.1f} 秒：第 {number + 1} 次请求，最多等 {limit:.1f} 秒")
        clock += limit
        if number < tries - 1:
            clock += waits[number] if budget is None else min(waits[number], max(0.0, budget - clock))
    return steps, clock


# ---- 故障演练 ----
def drill(strategy, down=(600, 2400), seconds=3600, timeout=10, retries=2, threshold=5, probe_every=30):
    """一小时里每秒来 1 个请求，主服务商在第 10 到第 40 分钟不可用（请求一直挂到超时）。
    strategy：“直连”“重试”“断路器加备用”。返回这一小时的统计。"""
    stats = {"失败": 0, "等了 10 秒以上": 0, "打到故障服务商": 0, "备用承担": 0, "恢复后多久切回": None}
    pending, failures, opened, next_probe = [], 0, None, 0.0       # pending：（结果出来的时刻，成功没有）
    for now in range(seconds):
        for item in sorted(item for item in pending if item[0] <= now):          # 先把已经出结果的请求记到断路器上
            pending.remove(item)
            if item[1]:
                if opened is not None and stats["恢复后多久切回"] is None and item[0] >= down[1]:
                    stats["恢复后多久切回"] = item[0] - down[1]
                failures, opened = 0, None
            else:
                failures += 1
                if failures >= threshold and opened is None:
                    opened, next_probe = item[0], item[0] + probe_every
        broken = down[0] <= now < down[1]
        if strategy == "断路器加备用":
            probing = opened is not None and now >= next_probe
            if opened is None or probing:
                if probing:
                    next_probe = now + probe_every
                stats["打到故障服务商"] += broken
                pending.append((now + (timeout if broken else 1.5), not broken))
                if broken:                                   # 主的超时了，转给备用，用户多等了一个超时
                    stats["等了 10 秒以上"] += 1
                    stats["备用承担"] += 1
            else:
                stats["备用承担"] += 1                         # 断路器开着：不再试主的，直接走备用
        else:
            attempts = 1 + (retries if strategy == "重试" else 0)
            if broken:
                stats["失败"] += 1
                stats["等了 10 秒以上"] += 1
                stats["打到故障服务商"] += attempts
    return stats


# ---- 下面是 chE4_live.py 录到的结果：10 句话各发 3 遍 ----
# 每个模型：（30 次里发出调用的次数，调用总数，原样通过校验，和预期的值一致）
TOOLCALLS = {"deepseek-flash": (30, 30, 30, 29), "deepseek-v4-pro": (29, 29, 29, 26)}
# 同一句话同一遍两个模型逐字段比：30 对里完全相同、一个调用一个没调用、优先级不同、日期不同、数量不同
COMPARE = (30, 22, 1, 4, 2, 1)
SAMPLES = [   # （员工的话，deepseek-flash 的调用，deepseek-v4-pro 的调用），原样
    ("申请 3 台显示器，下周五前到，抄送 E1002 和 E1003。",
     '{"title": "申请 3 台显示器", "priority": "中", "due_date": "2027-01-01", "quantity": 3, "notify": ["E1002", "E1003"]}',
     '{"title": "申请 3 台显示器", "priority": "中", "quantity": 3, "due_date": "2026-12-31", "notify": ["E1002", "E1003"]}'),
    ("VPN 连不上，帮我提个单，抄送我主管 E1002。",
     '{"title": "VPN 无法连接，需要排查处理", "priority": "中", "notify": ["E1002"]}',
     '{"title": "VPN 无法连接，请求处理", "priority": "高", "notify": ["E1002"]}'),
    ("打印机没墨了，不急。",
     '{"title": "打印机没墨了，需要更换墨盒", "priority": "低"}',
     None),
]


if __name__ == "__main__":
    print("一　额度：市场部的批量任务和服务台同时在用")
    arrivals = one_minute()
    sent = {tenant: sum(who == tenant for _, who in arrivals) for tenant in ("服务台", "市场部", "研发")}
    quotas = {"服务台": (60, 10), "市场部": (40, 10), "研发": (20, 5)}
    for label, passed in (("共用一个额度，先到先得", admit(arrivals)), ("每个租户一个令牌桶", admit(arrivals, quotas))):
        print(f"{label}：" + "，".join(f"{tenant} {passed.get(tenant, 0)} / {sent[tenant]}" for tenant in sent))

    print("\n二　路由：一天 10000 次请求，按任务选模型")
    for label, choose in (("全部用 deepseek-v4-pro", lambda task: "deepseek-v4-pro"), ("全部用 deepseek-flash", lambda task: "deepseek-flash"), ("按任务路由", ROUTES.get)):
        print(f"{label}：每天 {daily_cost(choose):.2f} 美元")

    print("\n三　超时预算：服务商一直不回")
    for label, options in (("每次等 10 秒，试 3 次，没有总预算", dict(budget=None, per_try=10, tries=3, waits=[1, 2])),
                           ("总预算 8 秒，每次最多等 4 秒，剩下不到 2 秒就不再试", dict(budget=8, per_try=4, tries=3, waits=[0.5, 1], floor=2))):
        steps, end = timeline(**options)
        print(f"{label}：")
        for step in steps:
            print("　" + step)
        print(f"　用户在第 {end:.1f} 秒得到结果")

    print("\n四　故障演练：一小时里每秒 1 个请求，主服务商中间 30 分钟不可用")
    print("失败的请求　等了 10 秒以上　打到故障服务商的调用　备用承担　做法")
    for strategy in ("直连", "重试", "断路器加备用"):
        stats = drill(strategy)
        print(f"{stats['失败']:>6}　　　{stats['等了 10 秒以上']:>6}　　　　　{stats['打到故障服务商']:>6}　　　　　　{stats['备用承担']:>6}　　　{strategy}")
    print(f"断路器加备用：主服务商恢复后 {drill('断路器加备用')['恢复后多久切回']:.1f} 秒切回")

    print("\n五　换了模型，工具调用还对不对（真实输出，10 句话各 3 遍）")
    for model, (called, total, valid, agree) in TOOLCALLS.items():
        print(f"{model}：30 次里发出调用 {called} 次，通过校验 {valid} / {total}，和预期的值一致 {agree} / {total}")
    pairs, same, one_side, priority, due, quantity = COMPARE
    print(f"两个模型逐字段比：{pairs} 对里完全相同 {same} 对，一个调用一个没调用 {one_side} 对，优先级不同 {priority} 对，日期不同 {due} 对，数量不同 {quantity} 对")
    for said, flash, pro in SAMPLES:
        print(said)
        for model, arguments in zip(MODELS, (flash, pro)):
            verdict = "没有调用工具，先反问了员工" if arguments is None else arguments + "　校验：" + ("通过" if not check(arguments)[1] else "；".join(check(arguments)[1]))
            print(f"　{model}：{verdict}")

    print("\n六　别的模型可能给出的写法（示意），网关先整理再校验")
    for arguments in ('{"title": "申请显示器", "priority": "urgent", "quantity": "3", "due_date": "2026/12/31"}',
                      '{"title": "申请显示器", "priority": "高", "quantity": "三台"}',
                      '{"title": "申请显示器", "priority": "高", "deadline": "2026-12-31"}'):
        before, after = check(arguments)[1], check(normalize(arguments))[1]
        print(f"{arguments}\n　原样：{'；'.join(before) or '通过'}\n　整理后：{'；'.join(after) or '通过'}")
    openai = {"choices": [{"message": {"tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "create_ticket", "arguments": '{"title": "报修投影仪", "priority": "高"}'}}]}}]}
    anthropic = {"content": [{"type": "text", "text": "我来提交。"}, {"type": "tool_use", "id": "toolu_1", "name": "create_ticket", "input": {"title": "报修投影仪", "priority": "高"}}]}
    print(f"两种形状转成同一种之后是否相同：{to_common(openai) == to_common(anthropic)}　{to_common(openai)}")
