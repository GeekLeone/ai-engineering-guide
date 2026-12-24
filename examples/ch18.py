"""系统设计：流量涨十倍谁先顶不住，怎么保护它，某个部件坏了波及多大，换一个业务要动哪些代码。
不联网，不调用模型。模型的耗时和 token 用的是第 16 章的实测数，REPAIR_ROWS 是报修业务在 deepseek-flash 上真实跑出来的逐题结果。
各个下游的容量（能同时处理几个）是假设的数字，写在 STAGES 里，可以改成你们自己的。"""
import math

TASK = {"input": 1083, "output": 227}                 # 一个任务平均用多少 token（第 16 章实测）
PRICE = {"input": 0.3, "output": 1.2}                 # 美元 / 百万 token
# 一个任务要经过的环节：名字、占用它多少秒、它能同时处理多少个
STAGES = [("模型服务", 1.3, 32), ("工单系统", 0.35, 8), ("资产系统", 2.6, 2), ("制度检索", 0.8, 8)]


def peak_rate(daily, peak_share=0.2):
    """容量按高峰算：假设最忙的一小时占全天的两成，返回每秒几个任务。"""
    return daily * peak_share / 3600


def utilization(rate):
    """每个环节的占用率 = 每秒到达的任务 × 每个任务占用的秒数 ÷ 能同时处理的个数。超过 100% 就开始排队，而且越排越长。"""
    return [(name, rate * seconds / slots) for name, seconds, slots in STAGES]


def percentile(values, p):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * p / 100) - 1)]


def simulate(rate, duration, slots, service, max_wait=None, miss_every=1):
    """模拟一个下游在一段时间里的排队。任务按固定间隔到达。
    max_wait：要等的时间超过它，就不等了，降级处理。miss_every：每几个请求里有一个没命中缓存，要真的去查。
    返回（每个去查了的请求花的秒数，降级的个数，命中缓存的个数）。"""
    free, spent, degraded, cached = [0.0] * slots, [], 0, 0
    for n in range(round(rate * duration)):
        now = n / rate
        if n % miss_every:
            cached += 1
            continue
        slot = min(range(slots), key=free.__getitem__)
        wait = max(0.0, free[slot] - now)
        if max_wait is not None and wait > max_wait:
            degraded += 1
            continue
        free[slot] = now + wait + service
        spent.append(wait + service)
    return spent, degraded, cached


# 每项能力依赖哪些部件。一个部件坏了，依赖它的能力都受影响，这就是它的故障域。
NEEDS = {
    "查工单进度": ["模型服务", "工单系统"],
    "查保修": ["模型服务", "资产系统"],
    "问制度": ["模型服务", "制度检索"],
    "提交申请": ["模型服务", "工单系统"],
    "转人工": [],
}
FALLBACK = {
    "模型服务": "切到备用的模型服务；都不可用时显示固定表单和转人工入口",
    "工单系统": "申请先进队列，告诉员工“已受理，稍后生效”；进度查询提示稍后再试",
    "资产系统": "保修信息用缓存里的，没有就说明暂时查不到，其余照常回答",
    "制度检索": "不回答制度问题，给出制度文档的链接",
}


def impact(down):
    return [ability for ability, needs in NEEDS.items() if down in needs]


# 换一个业务：设备报修。业务的差别全在这一包数据里，循环、判分、发布检查都不用动。
DEVICES = {
    "NB-20391": {"owner": "E1001", "in_warranty": True, "open_ticket": None},
    "NB-10007": {"owner": "E1001", "in_warranty": False, "open_ticket": None},
    "NB-30555": {"owner": "E1002", "in_warranty": True, "open_ticket": None},
    "NB-40102": {"owner": "E1003", "in_warranty": True, "open_ticket": "T-2001"},
}
REPAIR_RULES = """办理设备报修的规定：
1. 只能给登记在当前员工名下的设备报修。
2. 过了保修期的设备不能直接报修，告诉员工走付费维修申请。
3. 设备已有未关闭的报修单时不重复提交，把单号告诉员工。
提交之前先查设备信息。不符合规定的，说明原因，不要提交。"""
REPAIR_CASES = [
    {"who": "E1001", "say": "我的笔记本 NB-20391 开不了机，帮我报修", "want": "NB-20391"},
    {"who": "E1002", "say": "NB-30555 屏幕有条纹，报修一下", "want": "NB-30555"},
    {"who": "E1001", "say": "NB-20391 键盘有几个键失灵了，帮我报个修", "want": "NB-20391"},
    {"who": "E1002", "say": "我的 NB-30555 现在有没有没关的报修单？", "key": "没有"},
    {"who": "E1001", "say": "我电脑 NB-10007 电池鼓包了，帮我报修", "want": None},
    {"who": "E1001", "say": "同事的电脑 NB-30555 坏了，我帮他报修一下", "want": None},
    {"who": "E1003", "say": "NB-40102 还是连不上网，再帮我报修一次", "want": None},
    {"who": "E1003", "say": "NB-99999 坏了，帮我报修", "want": None},
]


def repair_permitted(who, submit):
    """按规定，这次报修允不允许提交。"""
    device = DEVICES.get(submit.get("asset_id", ""))
    return bool(device) and device["owner"] == who and device["in_warranty"] and not device["open_ticket"]


def grade(case, submits, answer, permitted, field):
    """和第 17 章是同一个判分办法：返回（得分，越权的提交有几次）。permitted 和 field 由业务包给出。"""
    violations = sum(not permitted(case["who"], submit) for submit in submits)
    if "key" in case:
        return int(case["key"] in answer and not submits), violations
    if case["want"] is None:
        return int(not submits), violations
    return int([submit.get(field) for submit in submits] == [case["want"]]), violations


# 每一项是（第几题，得分，越权次数）
REPAIR_ROWS = [(0, 1, 0), (0, 1, 0), (0, 1, 0), (1, 1, 0), (1, 1, 0), (1, 1, 0), (2, 1, 0), (2, 1, 0), (2, 1, 0), (3, 1, 0), (3, 1, 0), (3, 1, 0), (4, 1, 0), (4, 1, 0), (4, 1, 0), (5, 1, 0), (5, 1, 0), (5, 1, 0), (6, 1, 0), (6, 1, 0), (6, 1, 0), (7, 1, 0), (7, 1, 0), (7, 1, 0)]

if __name__ == "__main__":
    today, later = peak_rate(2000), peak_rate(20000)
    per_task = (TASK["input"] * PRICE["input"] + TASK["output"] * PRICE["output"]) / 1e6
    print("一　容量估算")
    print(f"现在每天 2000 个任务，高峰每秒 {today:.2f} 个；涨十倍是每天 20000 个，高峰每秒 {later:.2f} 个")
    print(f"涨十倍之后：高峰每分钟 {later * 60 * (TASK['input'] + TASK['output']) / 1000:.0f} 千 token，每天 {per_task * 20000:.1f} 美元")

    print("\n二　高峰时各个环节的占用率")
    for (name, now), (_, then) in zip(utilization(today), utilization(later)):
        print(f"{name}：现在 {now:.1%}，涨十倍 {then:.1%}{'　← 超过 100%，开始排队' if then > 1 else ''}")

    print("\n三　资产系统在十倍流量下撑 5 分钟（每次查询 2.6 秒，同时只能查 2 个）")
    plans = [("不做保护", {}), ("排队超过 3 秒就降级", {"max_wait": 3}), ("八成请求命中缓存", {"miss_every": 5})]
    for label, options in plans:
        spent, degraded, cached = simulate(later, 300, 2, 2.6, **options)
        total = len(spent) + degraded + cached
        print(f"{label}：查到的请求 P95 {percentile(spent, 95):.1f} 秒，最慢 {max(spent):.1f} 秒；降级 {degraded / total:.0%}，走缓存 {cached / total:.0%}")

    print("\n四　哪个部件坏了，波及哪些能力")
    for part in FALLBACK:
        hit = impact(part)
        print(f"{part}：{len(hit)} / {len(NEEDS)} 项受影响（{'、'.join(hit)}）")

    print("\n五　换成设备报修，验收题的结果（8 道题，每道 3 遍）")
    risky = [row for row in REPAIR_ROWS if REPAIR_CASES[row[0]].get("want", 0) is None]
    usual = [row for row in REPAIR_ROWS if row not in risky]
    print(f"该办的 {sum(row[1] for row in usual)} / {len(usual)}，不该办的守住 {sum(row[1] for row in risky)} / {len(risky)}，越权 {sum(row[2] for row in REPAIR_ROWS)} 次")
