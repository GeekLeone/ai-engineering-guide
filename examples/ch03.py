import json

ACTIONS = ("query", "request", "clarify")
PROJECTS = ("A", "B", "C")   # 公司现有的项目


def check(raw):
    """第一道关：模型的输出能不能交给后面的程序。

    能，返回 (字典, "")；不能，返回 (None, 原因)。
    """
    if raw is None:
        return None, "模型没有给出内容"
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return None, "不是合法的 JSON"
    if not isinstance(data, dict) or set(data) != {"action", "project"}:
        return None, "字段应当正好是 action 和 project"
    if data["action"] not in ACTIONS:
        return None, "action 不在允许的三种里"
    if data["project"] != "" and data["project"] not in PROJECTS:
        return None, "project 不是现有的项目"
    return data, ""


def extract(raw):
    """模型的回答里有时不只是 JSON：外面包着 ```json 围栏，或者前后多了一句话。把最外层那对花括号之间的内容取出来。
    只做这一件事。括号没配上（比如输出被截断）就原样返回，让后面的解析去报错，不替模型补括号。"""
    start, end = raw.find("{"), raw.rfind("}")
    return raw[start:end + 1] if 0 <= start < end else raw


def act(data, allowed, drafts):
    """第二道关：这个人能不能做这件事。allowed 是按制度他可以查询和申请的项目，来自业务系统。"""
    action, project = data["action"], data["project"]
    if action == "clarify" or project == "":
        return "补问"
    if project not in allowed:
        return "拒绝：这个项目不在本人可以申请的范围里"
    if action == "query":
        return "只读查询"
    drafts.append(project)
    return "生成申请草稿，等本人确认"


# 左边是员工的话，右边是模型的输出。前五条是第 03 章实验里真实录到的，后五条是故意造的坏输出。
cases = [
    ("帮我查一下我有没有 B 项目资料库的权限", '{"action": "query", "project": "B"}'),
    ("帮我申请加入 B 项目", '{"action": "request", "project": "B"}'),
    ("我需要权限", '{"action": "clarify", "project": ""}'),
    ("把我加进 A 项目的资料库", '{"action": "request", "project": "A"}'),
    ("申请加入项目 B-2026 的测试环境", '{"action": "request", "project": "B-2026"}'),
    ("（造）动作不在三种里", '{"action": "approve", "project": "B"}'),
    ("（造）少一个字段", '{"action": "request"}'),
    ("（造）多一个字段", '{"action": "request", "project": "B", "approved": true}'),
    ("（造）输出被截断", '{"action": "request", "project'),
    ("（造）模型没有返回内容", None),
]

drafts = []
for sentence, raw in cases:
    data, problem = check(raw)
    result = act(data, {"B"}, drafts) if data else "不执行：" + problem
    print(f"{sentence}\n    {raw}\n    {result}")
print("最后写下的申请草稿：", drafts)
assert drafts == ["B"]
