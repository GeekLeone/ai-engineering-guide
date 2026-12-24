"""实验 13：可替换的决策函数。工具仅查询当前会话允许访问的资料。"""
from time import monotonic

POLICY = {"P1": "不得继承旧权限", "P2": "库负责人审批"}
ACTIONS = {"read", "finish"}


def read(doc):
    return POLICY.get(doc)


def run(decide, *, budget=4, patience=2, seconds=5, tool=read, clock=monotonic):
    deadline = clock() + seconds
    facts, trace, seen = {}, [], set()
    stale = 0
    for _ in range(budget):
        if clock() >= deadline:
            return "超时", trace
        action = decide(dict(facts))
        if clock() >= deadline:
            return "超时", trace
        if not isinstance(action, tuple) or len(action) != 2:
            return "非法动作", trace
        name, arg = action
        if not isinstance(name, str) or name not in ACTIONS or not isinstance(arg, str):
            return "非法动作", trace
        if name == "finish":
            if arg or not {"P1", "P2"} <= facts.keys():
                return "拒绝提前结束", trace
            return "完成", trace
        doc = arg.strip().upper()
        if not doc or len(doc) > 32:
            return "非法参数", trace
        if doc in seen:
            trace.append(doc + ":跳过重复")
            stale += 1
        else:
            seen.add(doc)
            try:
                result = tool(doc)
            except TimeoutError:
                trace.append(doc + ":超时")
                return "超时", trace
            if clock() >= deadline:
                trace.append(doc + ":超时")
                return "超时", trace
            if result:
                facts[doc] = result
                stale = 0
                trace.append(doc + ":命中")
            else:
                trace.append(doc + ":空")
                stale += 1
        if stale >= patience:
            return "无进展", trace
    return "预算耗尽", trace


def normal(facts):
    for doc in ("P1", "P2"):
        if doc not in facts:
            return "read", doc
    return "finish", ""


if __name__ == "__main__":
    for label, decide, opts in [
        ("正常", normal, {}),
        ("重复", lambda _: ("read", " p1 "), {}),
        ("一直查空", lambda _: ("read", "P9"), {}),
        ("步数不足", normal, {"budget": 2}),
        ("提前宣布成功", lambda _: ("finish", ""), {}),
        ("尝试写入", lambda _: ("submit", "B"), {}),
    ]:
        status, trace = run(decide, **opts)
        print(f"{label} | {status} | {', '.join(trace) or '无工具调用'}")
