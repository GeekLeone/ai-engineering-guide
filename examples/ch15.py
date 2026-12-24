"""一个要等两天审批的任务：每做完一步存一次检查点，进程重启后从检查点接着做。
同一条审批事件来两次只算一次，两个进程同时恢复只有一个能成。不联网，不调用模型，用内存里的 SQLite 当磁盘。"""
import json
import sqlite3

STEPS = ["查制度", "提交申请", "等待审批", "通知员工"]


def open_disk():
    """这个连接代表磁盘。进程重启，它里面的东西还在。"""
    disk = sqlite3.connect(":memory:")
    disk.execute("CREATE TABLE tasks(id TEXT PRIMARY KEY, step INTEGER, state TEXT, version INTEGER, data TEXT)")
    disk.execute("CREATE TABLE events(id TEXT PRIMARY KEY)")
    disk.execute("CREATE TABLE effects(what TEXT)")                # 真正发生过的事：提交了几次，通知了几次
    return disk


def load(disk, task_id):
    row = disk.execute("SELECT step, state, version, data FROM tasks WHERE id=?", (task_id,)).fetchone()
    return {"id": task_id, "step": row[0], "state": row[1], "version": row[2], "data": json.loads(row[3])} if row else None


def save(disk, task, effect=None):
    """存检查点。只有磁盘上的版本号和手里这份一样才写得进去，写完版本号加一。
    这一步做的事（effect）和检查点写在同一个事务里，不会出现做了没记、记了没做。"""
    with disk:
        done = disk.execute("UPDATE tasks SET step=?, state=?, version=version+1, data=? WHERE id=? AND version=?",
                            (task["step"], task["state"], json.dumps(task["data"], ensure_ascii=False), task["id"], task["version"])).rowcount
        if not done:
            return False
        if effect:
            disk.execute("INSERT INTO effects VALUES(?)", (effect,))
    task["version"] += 1
    return True


def create(disk, task_id):
    with disk:
        disk.execute("INSERT INTO tasks VALUES(?, 0, '进行中', 0, '{}')", (task_id,))


def work(disk, task_id, checkpoint=True, crash_after=None):
    """一个进程干活：从检查点记的那一步接着做，做到要等人的地方停下。返回这次实际做了哪几步。"""
    task = load(disk, task_id) if checkpoint else {"id": task_id, "step": 0, "state": "进行中", "version": load(disk, task_id)["version"], "data": {}}
    did = []
    while task["state"] == "进行中":
        name = STEPS[task["step"]]
        did.append(name)
        if name == "等待审批":
            task["state"] = "等待审批"                         # 不占着进程干等，把状态存下就退出
            save(disk, task)
            break
        task["step"] += 1
        if task["step"] == len(STEPS):
            task["state"] = "完成"
        save(disk, task, effect=name if name in ("提交申请", "通知员工") else None)
        if crash_after == name:
            break                                             # 进程在这里挂了
    return did


def on_event(disk, event_id, task_id, decision):
    """审批系统发来一条事件。同一条事件不管来几次，状态只前进一次。"""
    with disk:
        if disk.execute("SELECT 1 FROM events WHERE id=?", (event_id,)).fetchone():
            return "这条事件处理过了，忽略"
        disk.execute("INSERT INTO events VALUES(?)", (event_id,))
        task = load(disk, task_id)
        if task["state"] != "等待审批":
            return f"任务现在是“{task['state']}”，不接受审批结果"
        task["data"]["decision"] = decision
        task["step"], task["state"] = task["step"] + 1, "进行中" if decision == "批准" else "已驳回"
        disk.execute("UPDATE tasks SET step=?, state=?, version=version+1, data=? WHERE id=?",
                     (task["step"], task["state"], json.dumps(task["data"], ensure_ascii=False), task_id))
    return f"收到“{decision}”，任务回到“{task['state']}”"


def effects(disk):
    rows = [row[0] for row in disk.execute("SELECT what FROM effects")]
    return f"提交了 {rows.count('提交申请')} 次，通知了 {rows.count('通知员工')} 次"


if __name__ == "__main__":
    print("一　每一步都存检查点，提交之后进程挂了")
    disk = open_disk()
    create(disk, "T1")
    print(f"第一个进程做了：{'、'.join(work(disk, 'T1', crash_after='提交申请'))}，然后挂了")
    print(f"磁盘上的检查点：第 {load(disk, 'T1')['step']} 步做完，状态“{load(disk, 'T1')['state']}”")
    print(f"重启后的进程做了：{'、'.join(work(disk, 'T1'))}")
    print(f"到目前为止：{effects(disk)}")

    print("\n二　不存检查点，重启后从头再来")
    other = open_disk()
    create(other, "T1")
    work(other, "T1", crash_after="提交申请")
    print(f"重启后的进程做了：{'、'.join(work(other, 'T1', checkpoint=False))}")
    print(f"到目前为止：{effects(other)}")

    print("\n三　两天后审批通过，审批系统把同一条事件发了两次")
    print(f"第一次：{on_event(disk, 'EV-881', 'T1', '批准')}")
    print(f"第二次：{on_event(disk, 'EV-881', 'T1', '批准')}")
    print(f"接着做：{'、'.join(work(disk, 'T1'))}。任务状态“{load(disk, 'T1')['state']}”")
    print(f"到目前为止：{effects(disk)}")
    print(f"任务完成后又来一条新的驳回事件：{on_event(disk, 'EV-882', 'T1', '驳回')}")

    print("\n四　两个进程同时恢复同一个任务")
    race = open_disk()
    create(race, "T2")
    first, second = load(race, "T2"), load(race, "T2")         # 两个进程都读到了版本 0
    for name, task in (("进程甲", first), ("进程乙", second)):
        task["step"] = 2
        print(f"{name} 手里是版本 {task['version']}，想写入“提交申请已完成”：{'写入成功' if save(race, task, effect='提交申请') else '被拒绝，版本已经变了，放弃并重新读取'}")
    print(f"到目前为止：{effects(race)}")
