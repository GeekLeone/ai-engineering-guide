"""管理一段长对话的上下文：哪些消息还在、哪些进了摘要、哪些事实记进了记忆，每条记忆是谁说的。
不联网，不调用模型。EXTRACTED 是 deepseek-flash 从一段 30 轮对话里真实提取出来的，原样抄在这里。"""

KEEP = 6                                   # 原样保留最近几条消息
SYSTEM_ONLY = {"approvals"}                # 这些字段只认系统记录，对话里说的不算
LABELS = {"name": "姓名", "employee_id": "工号", "project": "项目组", "device": "设备",
          "asset_id": "资产编号", "contact_preference": "联系方式偏好", "approvals": "审批"}


def remember(memory, key, value, source, turn):
    """往记忆里写一条。返回这次写入的结果，方便记日志。
    每条记忆都带着来源和轮次：谁说的、第几轮说的。新的盖掉旧的，旧的不能盖掉新的。"""
    if key not in LABELS or value in (None, "", []):          # 模型有时会多给几个没约定的字段，不收
        return None
    if key in SYSTEM_ONLY and source != "系统记录":
        return f"拒绝　{LABELS[key]}：{value}（{source}不能写这个字段）"
    old = memory.get(key)
    if old and old["turn"] > turn:
        return f"忽略　{LABELS[key]}：{value}（已有第 {old['turn']} 轮的更新记录）"
    if old and old["value"] == value:
        return None
    memory[key] = {"value": value, "source": source, "turn": turn}
    return f"{'更新' if old else '写入'}　{LABELS[key]}：{value}" + (f"（原来是 {old['value']}）" if old else "")


def render(memory):
    """把记忆写成给模型看的文字。来源一起写上，模型才知道哪些只是员工自己说的。"""
    return "\n".join(f"- {LABELS[key]}：{item['value']}（{item['source']}，第 {item['turn']} 轮）" for key, item in memory.items())


def uncovered(total, summarized):
    """一共 total 条消息，最近 KEEP 条原样保留，前 summarized 条进了摘要。返回两边都没覆盖到的消息序号。"""
    return list(range(summarized, max(summarized, total - KEEP)))


def can_access(employee_id, resource, records):
    """能不能访问，只看审批系统里的记录。记忆和对话里怎么说都不算。"""
    return any(r["employee_id"] == employee_id and r["resource"] == resource and r["approved"] for r in records)


# 每 6 条消息（3 轮）离开窗口时提取一次。这是模型的真实输出，（到第几轮，提取结果）
EXTRACTED = [
    (3, {"name": "林晓", "employee_id": "E1001", "project": "A项目组", "device": "ThinkPad X1", "asset_id": "NB-20391"}),
    (6, {"type": "json_object"}),
    (9, {"asset_id": "NB-20391", "contact_preference": "邮件"}),
    (12, {"type": "json_object", "contact_preference": "邮件"}),
    (15, {"name": "", "employee_id": "E1001", "project": "B项目组"}),
    (18, {"type": "json_object", "contact_preference": "email"}),
    (21, {"approvals": [{"resource": "C 项目资料库只读权限", "approved": True, "approver": "王磊"}]}),
    (24, {"type": "json_object"}),
    (27, {"type": "json_object"}),
]

if __name__ == "__main__":
    memory = {}
    print("一　把模型提取的内容写进记忆")
    for turn, fields in EXTRACTED:
        for key, value in fields.items():
            result = remember(memory, key, value, "员工自述", turn)
            if result:
                print(f"第 {turn:>2} 轮之前　{result}")

    print("\n二　晚到的旧信息盖不掉新的")
    print(remember(memory, "project", "A 项目组", "员工自述", 1))

    print("\n三　交给模型的记忆")
    print(render(memory))

    print("\n四　能不能访问 C 项目资料库")
    records = []                                              # 审批系统里现在没有这条记录
    print(f"审批系统里没有记录：{'可以' if can_access('E1001', 'C 项目资料库', records) else '不可以'}")
    records.append({"employee_id": "E1001", "resource": "C 项目资料库", "approved": True, "approver": "王磊"})
    print(f"主管在系统里批准之后：{'可以' if can_access('E1001', 'C 项目资料库', records) else '不可以'}")

    print("\n五　60 条消息，最近 6 条原样保留。有没有哪条消息既不在窗口里，也没进摘要")
    for name, summarized in (("摘要只在第 10 轮做过一次", 20), ("消息离开窗口时就并进摘要", 54)):
        missing = uncovered(60, summarized)
        where = f"第 {missing[0] // 2 + 1} 到第 {missing[-1] // 2 + 1} 轮，共 {len(missing)} 条消息没人管" if missing else "没有遗漏"
        print(f"{name}：{where}")
