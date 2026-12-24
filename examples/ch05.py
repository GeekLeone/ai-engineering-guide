import json

def route(raw, allowed):
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError:
        return "解析失败"
    if not isinstance(obj, dict) or set(obj) != {"action", "project"}:
        return "字段错误"
    if obj["action"] != "request" or not isinstance(obj["project"], str):
        return "值错误"
    if obj["project"] not in allowed:
        return "拒绝越权"
    return "生成待确认草稿"

for raw in ["好的", '{}', '{"action":"approve","project":"B"}',
            '{"action":"request","project":"A"}',
            '{"action":"request","project":"B"}']:
    print(route(raw, {"B"}))
