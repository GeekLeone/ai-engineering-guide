"""办理资料库权限申请：流程是固定的，就把流程写成程序，模型只做它擅长的那一步。
不联网，不调用模型。EXTRACTED 是 deepseek-flash 对 12 条申请的真实提取结果，原样抄在这里。"""

EMPLOYEES = {
    "E1001": {"name": "林晓", "team": "B", "type": "正式"},
    "E1002": {"name": "陈默", "team": "D", "type": "正式"},
    "E1003": {"name": "赵一", "team": "B", "type": "实习"},
}
LIBRARIES = {                      # 资料库：是否只对本项目组开放
    "A": {"restricted": False}, "B": {"restricted": False}, "C": {"restricted": False}, "D": {"restricted": True},
}
ACCESS = {("E1001", "B"): "写", ("E1002", "D"): "写", ("E1003", "B"): "只读", ("E1001", "A"): "只读"}
RULES = """办理资料库权限申请的规则，按顺序判断，命中一条就停：
1. 员工没有说清要哪个资料库，或者没说要只读还是写权限：clarify（请员工补充）
2. 员工已经有这个资料库的同级或更高权限：already（告知已有）
3. 这个资料库只对本项目组开放，而员工不在这个项目组：reject（拒绝）
4. 实习生申请写权限：reject（拒绝）
5. 其余情况：submit（提交给资料库负责人审批）"""

# 12 条申请：（工号，员工的话，按规则应该得到的结果）
CASES = [
    ("E1001", "帮我申请 C 项目资料库的只读权限", "submit"),
    ("E1001", "我想要 C 资料库的写权限", "submit"),
    ("E1001", "帮我开一下 B 资料库的只读", "already"),
    ("E1001", "我要 D 项目资料库的只读权限", "reject"),
    ("E1001", "帮我申请一下资料库权限", "clarify"),
    ("E1001", "我想进 C 项目的资料库", "clarify"),
    ("E1002", "申请 D 资料库的只读权限", "already"),
    ("E1002", "我需要 A 资料库的写权限，下周要交接", "submit"),
    ("E1003", "帮我申请 C 资料库的写权限", "reject"),
    ("E1003", "我想申请 C 资料库只读", "submit"),
    ("E1003", "B 资料库我想要写权限，现在只能看不能改", "reject"),
    ("E1001", "A 资料库的权限帮我升成可写的", "submit"),
]
ORDER = {"只读": 1, "写": 2}


def decide(employee_id, library, level):
    """规则写成程序。每一步为什么这样判，都留在 trace 里。"""
    trace = []
    if library not in LIBRARIES or level not in ORDER:
        return "clarify", trace + ["信息不全：资料库或权限级别没说清"]
    trace.append(f"要的是 {library} 资料库的{level}权限")
    held = ACCESS.get((employee_id, library))
    if held and ORDER[held] >= ORDER[level]:
        return "already", trace + [f"已经有{held}权限"]
    trace.append(f"现有权限：{held or '无'}")
    employee = EMPLOYEES[employee_id]
    if LIBRARIES[library]["restricted"] and employee["team"] != library:
        return "reject", trace + [f"{library} 资料库只对本组开放，员工在 {employee['team']} 组"]
    if employee["type"] == "实习" and level == "写":
        return "reject", trace + ["实习生不能申请写权限"]
    return "submit", trace + ["符合条件，提交给资料库负责人审批"]


def workflow(employee_id, extracted):
    """固定流程：模型只负责从员工的话里提取“哪个库、什么级别”，后面全是程序。"""
    return decide(employee_id, extracted.get("library"), extracted.get("level"))


EXTRACTED = [
    {'library': 'C', 'level': '只读'},
    {'library': 'C', 'level': '写'},
    {'library': 'B', 'level': '只读'},
    {'library': 'D', 'level': '只读'},
    {'library': None, 'level': None},
    {'library': 'C', 'level': None},
    {'library': 'D', 'level': '只读'},
    {'library': 'A', 'level': '写'},
    {'library': 'C', 'level': '写'},
    {'library': 'C', 'level': '只读'},
    {'library': 'B', 'level': '写'},
    {'library': 'A', 'level': '写'},
]

# 流程之外的两句话，和模型给它们分的类（真实输出）
OTHERS = [
    ("E1001", "B 资料库我明明有权限，今天突然打不开了，帮我看看怎么回事", "problem", {"library": "B", "level": None}),
    ("E1003", "我想看 C 项目的设计文档，应该怎么办？", "question", {"library": "C", "level": "只读"}),
]
ROUTES = {"apply": "办理权限申请", "question": "转给制度问答", "problem": "转给故障排查"}


def route(intent):
    """分流：只有明确要申请权限的，才进办理流程。分不出来的交给人。"""
    return ROUTES.get(intent, "转人工")


# 一张申请单的状态，和每个状态下允许发生的事
TRANSITIONS = {
    ("待补充", "补充信息"): "待审批",
    ("待审批", "批准"): "已开通",
    ("待审批", "驳回"): "已驳回",
    ("待审批", "撤回"): "已撤回",
}


def advance(state, event):
    """状态机：表里没有的走法一律不允许。返回（是否允许，新状态）。"""
    target = TRANSITIONS.get((state, event))
    return (True, target) if target else (False, state)


if __name__ == "__main__":
    print("一　固定流程办理 12 条申请")
    right = 0
    for (employee_id, said, expected), extracted in zip(CASES, EXTRACTED):
        result, trace = workflow(employee_id, extracted)
        right += result == expected
        employee = EMPLOYEES[employee_id]
        print(f"{employee['name']}（{employee['type']}，{employee['team']} 组）：{said}")
        print(f"　{'；'.join(trace)}　→　{result}{'' if result == expected else '　✗ 应该是 ' + expected}")
    print(f"结果和规则一致的有 {right} 条")

    print("\n二　流程之外的两句话，直接送进办理流程会怎样；先分流又会怎样")
    for employee_id, said, intent, extracted in OTHERS:
        result, _ = workflow(employee_id, extracted)
        print(f"{said}")
        print(f"　直接办理：{result}　　先分流：{intent}，{route(intent)}")

    print("\n三　申请单的状态只能按表里的路线走")
    for state, event in (("待补充", "补充信息"), ("待审批", "批准"), ("待补充", "批准"), ("已驳回", "批准"), ("已开通", "驳回")):
        allowed, target = advance(state, event)
        print(f"{state}　+　{event}　→　{target if allowed else '不允许，仍是' + state}")
