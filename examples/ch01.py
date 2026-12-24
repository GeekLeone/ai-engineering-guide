events = [
    {"ticket": "A", "version": 2, "state": "已批准"},
    {"ticket": "A", "version": 1, "state": "待审批"},
    {"ticket": "A", "version": 2, "state": "已批准"},
    {"ticket": "B", "state": "已关闭"},
]
latest = {}
for row in events:
    ticket = row.get("ticket")
    version = row.get("version")
    state = row.get("state")
    if not ticket or type(version) is not int or version < 1 or not state:
        print("缺少有效字段", ticket)
        continue
    old = latest.get(ticket)
    if old is None or version > old[0]:
        latest[ticket] = (version, state)
    elif version == old[0] and state != old[1]:
        latest[ticket] = (version, "冲突待核对")
print(latest)
