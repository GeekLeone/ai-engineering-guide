"""把第 11 章手写的固定流程、第 09 章手写的循环搬到 LangGraph 上，看框架替你做了什么、又让你看不见什么。
不联网，不调用模型。需要先 pip install langgraph（这份输出是在 1.3.6 上跑出来的）。
EXTRACTED 是 deepseek-flash 对 12 条申请的真实提取结果，和第 11 章用的是同一份。"""
import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

EMPLOYEES = {
    "E1001": {"name": "林晓", "team": "B", "type": "正式"},
    "E1002": {"name": "陈默", "team": "D", "type": "正式"},
    "E1003": {"name": "赵一", "team": "B", "type": "实习"},
}
LIBRARIES = {"A": {"restricted": False}, "B": {"restricted": False}, "C": {"restricted": False}, "D": {"restricted": True}}
ACCESS = {("E1001", "B"): "写", ("E1002", "D"): "写", ("E1003", "B"): "只读", ("E1001", "A"): "只读"}
ORDER = {"只读": 1, "写": 2}
# 12 条申请：（工号，员工的话，按规则应该得到的结果，模型提取出的资料库和级别）
CASES = [
    ("E1001", "帮我申请 C 项目资料库的只读权限", "submit", {"library": "C", "level": "只读"}),
    ("E1001", "我想要 C 资料库的写权限", "submit", {"library": "C", "level": "写"}),
    ("E1001", "帮我开一下 B 资料库的只读", "already", {"library": "B", "level": "只读"}),
    ("E1001", "我要 D 项目资料库的只读权限", "reject", {"library": "D", "level": "只读"}),
    ("E1001", "帮我申请一下资料库权限", "clarify", {"library": None, "level": None}),
    ("E1001", "我想进 C 项目的资料库", "clarify", {"library": "C", "level": None}),
    ("E1002", "申请 D 资料库的只读权限", "already", {"library": "D", "level": "只读"}),
    ("E1002", "我需要 A 资料库的写权限，下周要交接", "submit", {"library": "A", "level": "写"}),
    ("E1003", "帮我申请 C 资料库的写权限", "reject", {"library": "C", "level": "写"}),
    ("E1003", "我想申请 C 资料库只读", "submit", {"library": "C", "level": "只读"}),
    ("E1003", "B 资料库我想要写权限，现在只能看不能改", "reject", {"library": "B", "level": "写"}),
    ("E1001", "A 资料库的权限帮我升成可写的", "submit", {"library": "A", "level": "写"}),
]


def decide(employee_id, library, level):
    """第 11 章手写的版本：一个函数，四个 if，从上往下判。"""
    if library not in LIBRARIES or level not in ORDER:
        return "clarify"
    held = ACCESS.get((employee_id, library))
    if held and ORDER[held] >= ORDER[level]:
        return "already"
    if LIBRARIES[library]["restricted"] and EMPLOYEES[employee_id]["team"] != library:
        return "reject"
    if EMPLOYEES[employee_id]["type"] == "实习" and level == "写":
        return "reject"
    return "submit"


class Apply(TypedDict, total=False):
    """图里流转的状态。每个节点读它，返回要改的那几项。"""
    employee_id: str
    library: str
    level: str
    result: str


def check_complete(state):
    return {"result": "clarify"} if state.get("library") not in LIBRARIES or state.get("level") not in ORDER else {}


def check_held(state):
    held = ACCESS.get((state["employee_id"], state["library"]))
    return {"result": "already"} if held and ORDER[held] >= ORDER[state["level"]] else {}


def check_rules(state):
    employee = EMPLOYEES[state["employee_id"]]
    if LIBRARIES[state["library"]]["restricted"] and employee["team"] != state["library"]:
        return {"result": "reject"}
    return {"result": "reject" if employee["type"] == "实习" and state["level"] == "写" else "submit"}


def build_workflow():
    """同一套规则写成图：三个节点，节点之间的走法写在边上。有了结果就结束，没有就往下走。"""
    graph = StateGraph(Apply)
    graph.add_node("信息齐不齐", check_complete)
    graph.add_node("是否已有权限", check_held)
    graph.add_node("按规定判", check_rules)
    graph.add_edge(START, "信息齐不齐")
    graph.add_conditional_edges("信息齐不齐", lambda state: END if state.get("result") else "是否已有权限", ["是否已有权限", END])
    graph.add_conditional_edges("是否已有权限", lambda state: END if state.get("result") else "按规定判", ["按规定判", END])
    graph.add_edge("按规定判", END)
    return graph.compile()


# ---- 循环 ----
FALLBACK = "这个问题我没能处理好，已转给服务台的同事，稍后回复你。"


def stuck_model(messages):
    """一个卡住的模型：不管工具返回什么，都再查一遍同一个资料库。第 09 章在真实模型上见过这种情况。"""
    return {"role": "assistant", "tool_calls": [{"name": "get_access", "arguments": {"library": "C"}}]}


def hand_loop(model, max_requests=8):
    """第 09 章手写的循环：数着请求次数，到了上限就停，给一个兜底回答。返回（回答，请求了几次模型）。"""
    messages, requests = [], 0
    while requests < max_requests:
        message = model(messages)
        requests += 1
        if not message.get("tool_calls"):
            return message["content"], requests
        messages += [message, {"role": "tool", "content": "无"}]
    return FALLBACK, requests


class Chat(TypedDict, total=False):
    messages: Annotated[list, operator.add]      # 每个节点返回的消息接在后面，不是覆盖
    requests: int
    answer: str


def build_loop(model, counter, max_requests=None):
    """同一个循环写成图：模型节点和工具节点互相连着，模型不再要工具时结束。
    max_requests 不给，就完全交给框架自己的上限；给了，就在状态里自己数。"""
    def call_model(state):
        counter[0] += 1
        return {"messages": [model(state.get("messages", []))], "requests": state.get("requests", 0) + 1}

    def call_tools(state):
        return {"messages": [{"role": "tool", "content": "无"}]}

    def after_model(state):
        if not state["messages"][-1].get("tool_calls"):
            return END
        return "兜底" if max_requests and state["requests"] >= max_requests else "工具"

    graph = StateGraph(Chat)
    graph.add_node("模型", call_model)
    graph.add_node("工具", call_tools)
    graph.add_node("兜底", lambda state: {"answer": FALLBACK})
    graph.add_edge(START, "模型")
    graph.add_conditional_edges("模型", after_model, ["工具", "兜底", END])
    graph.add_edge("工具", "模型")
    graph.add_edge("兜底", END)
    return graph.compile()


def run_graph_loop(max_requests=None, recursion_limit=None):
    """返回（结果是什么，模型被请求了几次）。"""
    counter = [0]
    app = build_loop(stuck_model, counter, max_requests)
    try:
        final = app.invoke({}, {"recursion_limit": recursion_limit} if recursion_limit else None)
        return final.get("answer", "正常结束"), counter[0]
    except GraphRecursionError as error:
        return "抛出 GraphRecursionError：" + str(error).split(".")[0], counter[0]


# ---- 等审批：暂停和恢复 ----
class Ticket(TypedDict, total=False):
    library: str
    approved: bool
    status: str


def build_approval(sent, split):
    """提交申请 → 等负责人审批 → 开通或驳回。interrupt() 让图停在这里，把状态存进 checkpointer。
    split=False：通知负责人和等审批写在同一个节点里。split=True：通知单独一个节点。"""
    def notify(state):
        sent.append(f"通知负责人：请审批 {state['library']} 资料库的申请")
        return {}

    def wait(state):
        if not split:
            notify(state)
        answer = interrupt({"问题": f"是否批准 {state['library']} 资料库的申请"})      # 第一次执行到这里会停下
        return {"approved": answer == "批准"}

    graph = StateGraph(Ticket)
    graph.add_node("等审批", wait)
    graph.add_node("收尾", lambda state: {"status": "已开通" if state["approved"] else "已驳回"})
    if split:
        graph.add_node("通知", notify)
        graph.add_edge(START, "通知")
        graph.add_edge("通知", "等审批")
    else:
        graph.add_edge(START, "等审批")
    graph.add_edge("等审批", "收尾")
    graph.add_edge("收尾", END)
    return graph


if __name__ == "__main__":
    print("一　固定流程：手写的函数，和写成图的版本")
    app = build_workflow()
    same = 0
    for number, (employee_id, said, expected, extracted) in enumerate(CASES):
        by_hand = decide(employee_id, extracted["library"], extracted["level"])
        path, by_graph = [], None
        for update in app.stream({"employee_id": employee_id, **extracted}, stream_mode="updates"):
            for node, change in update.items():
                path.append(node)
                by_graph = (change or {}).get("result", by_graph)
        same += by_hand == by_graph == expected
        if number in (0, 2, 4, 8):
            print(f"{said}\n　手写：{by_hand}　　图：{' → '.join(path)} → {by_graph}")
    print(f"12 条申请，手写、图、规则三者一致的有 {same} 条")
    print("框架按图的定义画出来的走法：")
    names = {"__start__": "开始", "__end__": "结束"}
    for edge in app.get_graph().edges:
        print(f"　{names.get(edge.source, edge.source)} {'⇢' if edge.conditional else '→'} {names.get(edge.target, edge.target)}")
    print("\n二　循环：模型卡住了，反复查同一个资料库")
    answer, requests = hand_loop(stuck_model)
    print(f"手写的循环（上限 8 次）　　　　　　　请求模型 {requests} 次　{answer}")
    for label, options in (("图，什么都不设", {}), ("图，recursion_limit=16", {"recursion_limit": 16}), ("图，自己在状态里数到 8", {"max_requests": 8})):
        answer, requests = run_graph_loop(**options)
        print(f"{label:　<14}　请求模型 {requests} 次　{answer}")

    print("\n三　等审批：停下来，过后接着走")
    sent, saver = [], InMemorySaver()
    thread = {"configurable": {"thread_id": "申请单-1"}}
    app = build_approval(sent, split=False).compile(checkpointer=saver)
    first = app.invoke({"library": "C"}, thread)
    print(f"第一次运行停在：{app.get_state(thread).next[0]}，带出来的问题：{first['__interrupt__'][0].value['问题']}")
    app = build_approval(sent, split=False).compile(checkpointer=saver)        # 重新建一个图对象，只有存储是同一个
    final = app.invoke(Command(resume="批准"), thread)
    print(f"负责人批准之后接着运行，结果：{final['status']}")
    print(f"存储里留下了 {len(list(app.get_state_history(thread)))} 份状态快照")
    print(f"通知负责人的消息发了 {len(sent)} 次")
    sent = []
    app = build_approval(sent, split=True).compile(checkpointer=InMemorySaver())
    app.invoke({"library": "C"}, thread)
    app.invoke(Command(resume="批准"), thread)
    print(f"把通知拆成单独一个节点之后，发了 {len(sent)} 次")
