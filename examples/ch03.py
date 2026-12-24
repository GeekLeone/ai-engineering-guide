import json

def messages(text):
    return [{"role":"system","content":"只输出 action 和 project。动作限 query、request、clarify。未指定项目时用 clarify 和空字符串。"},
            {"role":"user","content":text}]

def route(raw, allowed, drafts):
    if raw is None:
        return "模型拒答"
    try:
        obj = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return "解析失败"
    if not isinstance(obj, dict) or set(obj) != {"action","project"}:
        return "字段错误"
    action, project = obj["action"], obj["project"]
    if action not in ("query","request","clarify") or not isinstance(project,str):
        return "值错误"
    if action == "clarify" or not project.strip():
        return "补问项目"
    if project not in allowed:
        return "拒绝越权"
    if action == "query":
        return "只读查询"
    drafts.append(project)
    return "生成待确认草稿"

cases = [
    ("帮我查 B", {"action":"query","project":"B"}),
    ("我需要权限", {"action":"clarify","project":""}),
    ("申请 B", {"action":"request","project":"B"}),
    ("批准 B", {"action":"approve","project":"B"}),
    ("申请 A", {"action":"request","project":"A"}),
    ("漏掉字段", {"action":"request"}),
    ("无法回答", None),
]
drafts = []
for text, prediction in cases:
    request = messages(text)
    raw = json.dumps(prediction) if prediction is not None else None
    print(request[1]["content"], route(raw, {"B"}, drafts))
print("所有草稿", drafts)
assert drafts == ["B"]
