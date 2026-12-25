"""一个 Agent 查资料回答问题，和拆成“规划、几个检索员、核对员、汇总”几个 Agent，比结果、耗时和费用。
不联网，不调用模型。RUNS、BRANCHES、CLASH 是 deepseek-flash 的真实结果，由 chE2_live.py 录下后抄在这里。"""
import re

# 资料库：14 份 IT 制度和问答。kind 是文件的性质，date 是生效日期。
DOCS = {
    "D01": {"title": "新员工入职 IT 手续", "kind": "制度", "date": "2026-03-01",
            "text": "新员工的域账号和邮箱由人力资源部在入职前提交开通单，IT 服务台在 1 个工作日内开通。笔记本电脑在入职当天到行政前台领取，领取时核对资产编号并签字。"},
    "D02": {"title": "办公设备管理规定", "kind": "制度", "date": "2025-07-01",
            "text": "笔记本电脑使用满 4 年可以申请更换。设备出现故障的，在服务台提交报修单，服务台在 2 个工作日内响应。设备丢失的，须在 24 小时内报告服务台和行政部。"},
    "D03": {"title": "VPN 使用规定（2025 版）", "kind": "制度", "date": "2025-01-01",
            "text": "员工申请 VPN 须经直属主管审批，IT 服务台在 3 个工作日内开通。VPN 账号有效期 6 个月，到期须重新申请。实习生不得申请 VPN。"},
    "D04": {"title": "VPN 使用规定（2026 版）", "kind": "制度", "date": "2026-01-01",
            "text": "员工申请 VPN 须经直属主管审批，并完成线上安全培训，IT 服务台在 1 个工作日内开通。VPN 账号有效期 12 个月。实习生经直属主管和安全组双重审批后可以申请，有效期不超过实习期。"},
    "D05": {"title": "资料库权限管理办法", "kind": "制度", "date": "2025-10-01",
            "text": "申请项目资料库权限，由资料库负责人审批。只对本项目组开放的资料库，其他项目组的员工不能申请。实习生只能申请只读权限，不能申请写权限。"},
    "D06": {"title": "员工离职 IT 交接规定", "kind": "制度", "date": "2025-09-01",
            "text": "员工离职当日 18:00 域账号停用，VPN 和各资料库权限同时收回。笔记本电脑等设备须在离职当日归还行政前台。邮箱保留 30 天后删除，保留期间的来信自动转给直属主管。"},
    "D07": {"title": "密码与双因素认证规定", "kind": "制度", "date": "2025-06-01",
            "text": "域账号密码每 90 天须更换一次。连续输错 5 次，账号自动锁定，须联系 IT 服务台解锁。通过 VPN 远程访问时必须使用双因素认证，认证器在服务台绑定。"},
    "D08": {"title": "软件安装管理规定", "kind": "制度", "date": "2025-04-01",
            "text": "白名单内的软件可以在软件中心自助安装。白名单以外的软件须提交申请，由安全组审批，2 个工作日内答复。实习生安装白名单以外的软件，还须直属主管同意。"},
    "D09": {"title": "出差设备借用办法", "kind": "制度", "date": "2025-05-01",
            "text": "出差可以向服务台借用备用笔记本，须至少提前 2 个工作日申请，借用期最长 14 天。归还时由服务台清除数据。"},
    "D10": {"title": "邮箱与群组管理", "kind": "制度", "date": "2025-03-01",
            "text": "员工邮箱容量为 50GB。部门邮件群组的增删成员，由部门助理在服务台提交。"},
    "D11": {"title": "访客网络使用须知", "kind": "制度", "date": "2025-02-01",
            "text": "访客 Wi-Fi 账号在前台登记后发放，当天有效。访客设备不得接入办公网络。"},
    "D12": {"title": "IT 常见问题（服务台整理）", "kind": "问答", "date": "2024-11-01",
            "text": "问：笔记本用几年可以换新？答：一般用满 3 年就可以申请更换。问：密码忘了怎么办？答：联系服务台重置。问：VPN 多久能开通？答：主管批了之后 3 个工作日。"},
    "D13": {"title": "实习生 IT 须知", "kind": "问答", "date": "2025-09-01",
            "text": "实习生的域账号和邮箱与正式员工相同，入职当天开通。实习生不能申请 VPN。实习生可以申请资料库的只读权限。实习结束当日账号停用。"},
    "D14": {"title": "会议室设备使用说明", "kind": "问答", "date": "2025-08-01",
            "text": "会议室的投屏设备支持无线投屏。视频会议设备出现故障的，拨打服务台电话。"},
}
# 8 个问题。facts 是答案里必须出现的事实（正则），stale 是过期或不正式的说法，出现一条就算说错了一处。
QUESTIONS = [
    {"id": "窄1", "ask": "域账号密码输错几次会被锁？锁了之后找谁？", "facts": [r"5\s*次", r"服务台"], "stale": []},
    {"id": "窄2", "ask": "出差借备用笔记本，最长能借多久？", "facts": [r"14\s*天"], "stale": []},
    {"id": "窄3", "ask": "现在申请 VPN，批了之后多久能开通？", "facts": [r"1\s*个工作日"], "stale": [r"3\s*个工作日"]},
    {"id": "窄4", "ask": "笔记本电脑用满几年可以申请换新？", "facts": [r"4\s*年"], "stale": [r"3\s*年"]},
    {"id": "宽1", "ask": "下周有一位正式员工入职。从域账号、电脑、VPN 到项目资料库权限，各要办什么、找谁、多久能办好？",
     "facts": [r"人力资源|HR", r"1\s*个工作日", r"行政前台", r"主管", r"安全培训", r"资料库负责人"], "stale": [r"3\s*个工作日"]},
    {"id": "宽2", "ask": "一位同事下个月离职。账号、VPN、资料库权限、电脑、邮箱，IT 这边各在什么时候怎么处理？",
     "facts": [r"18[:：]00", r"收回", r"行政前台", r"30\s*天", r"主管"], "stale": []},
    {"id": "宽3", "ask": "新来的实习生想知道：VPN、资料库权限、装软件这三件事，他和正式员工有什么不一样？",
     "facts": [r"双重审批|安全组", r"实习期", r"只读", r"白名单"], "stale": [r"不[能得]申请\s*VPN"]},
    {"id": "宽4", "ask": "我下周要出差两周，需要借电脑并且远程访问公司系统。设备和远程访问各要提前准备什么？",
     "facts": [r"2\s*个工作日", r"14\s*天", r"安全培训", r"双因素", r"主管"], "stale": [r"3\s*个工作日"]},
]
RULE = "资料之间有矛盾时：正式制度优先于问答类的整理稿；同为制度的，以生效日期新的为准。"
PRICE = {"hit": 0.006, "miss": 0.3, "output": 1.2}      # deepseek-flash，美元每百万 token


def search(query, top=3):
    """按字面重合找资料：把问句拆成两个字的片段，看每份资料里出现了多少个。返回前几份的编号、标题和开头。"""
    pieces = {query[i:i + 2] for i in range(len(query) - 1)}
    scored = sorted(((sum(piece in doc["title"] + doc["text"] for piece in pieces), doc_id) for doc_id, doc in DOCS.items()), key=lambda pair: (-pair[0], pair[1]))
    return [{"id": doc_id, "title": DOCS[doc_id]["title"], "kind": DOCS[doc_id]["kind"], "date": DOCS[doc_id]["date"],
             "snippet": DOCS[doc_id]["text"][:30] + "…"} for score, doc_id in scored[:top] if score]


def read(doc_id):
    doc = DOCS.get(doc_id)
    return dict(doc, id=doc_id) if doc else {"error": "没有这份资料"}


SUPERSEDED = r"旧|原|已|不再|取代|废止|为准|2025|问答|整理稿|此前|之前|曾"


def stale_claims(question, answer):
    """过期的说法出现了几处。提到旧说法的同时说明了它已经不适用（“旧版是 3 个工作日，已被取代”），不算。"""
    count = 0
    for pattern in question["stale"]:
        for found in re.finditer(pattern, answer):
            around = answer[max(0, found.start() - 30):found.end() + 30]
            count += not re.search(SUPERSEDED, around)
    return count


def grade(question, answer):
    """返回（说对了几条必须的事实，一共几条，把过期的说法当成结论说了几处）。"""
    hit = sum(bool(re.search(pattern, answer)) for pattern in question["facts"])
    return hit, len(question["facts"]), stale_claims(question, answer)


def cost(usage):
    """按命中缓存、没命中缓存、输出三种 token 的单价算一次任务的费用，单位是美分。"""
    return (usage["hit"] * PRICE["hit"] + usage["miss"] * PRICE["miss"] + usage["output"] * PRICE["output"]) / 1e6 * 100


FAMILY = {"D03": "VPN 使用规定", "D04": "VPN 使用规定"}      # 同一份制度的不同版本，登记成一家


def current(doc_ids):
    """程序能裁决的矛盾：同一份制度有几个版本，只留生效日期最新的那一版。返回（留下的，去掉的）。"""
    newest = {}
    for doc_id in doc_ids:
        family = FAMILY.get(doc_id, doc_id)
        if family not in newest or DOCS[doc_id]["date"] > DOCS[newest[family]]["date"]:
            newest[family] = doc_id
    kept = [doc_id for doc_id in doc_ids if newest[FAMILY.get(doc_id, doc_id)] == doc_id]
    return kept, [doc_id for doc_id in doc_ids if doc_id not in kept]


def merge(branches, keep_failed):
    """把几个检索员的结果合到一起交给汇总。keep_failed=False：失败的分支直接丢掉。True：留一条“这部分没查到”的记录。"""
    lines = []
    for branch in branches:
        if branch["ok"]:
            lines.append(f"【{branch['task']}】{branch['found']}")
        elif keep_failed:
            lines.append(f"【{branch['task']}】没有查到：{branch['error']}。回答时必须说明这一部分没有查到，不要自己补。")
    return "\n".join(lines)


# ---- 下面是 chE2_live.py 在 deepseek-flash 上录到的结果：8 个问题各问 3 遍 ----
# 每种做法：说对的事实、应有的事实、请求次数、输入 token、输出 token、耗时（秒）、费用（美分），都是每次任务的平均
RUNS = {
    "窄": {"单个 Agent": (15, 15, 3.0, 2018, 206, 2.4, 0.0479), "一组 Agent，第一版": (13, 15, 8.4, 6648, 694, 6.0, 0.1551), "一组 Agent，改过检索员": (15, 15, 7.2, 4397, 635, 4.7, 0.1304)},
    "宽": {"单个 Agent": (59, 60, 4.0, 4673, 584, 4.1, 0.1146), "一组 Agent，第一版": (41, 60, 19.2, 21440, 2314, 10.3, 0.4831), "一组 Agent，改过检索员": (59, 60, 15.8, 14750, 2456, 8.0, 0.4588)},
}
# 检索分支的去向：（派出的分支，失败的分支）。第一版失败的 28 个全是查满 5 次还没交卷
BRANCHES = {"一组 Agent，第一版": (55, 28), "一组 Agent，改过检索员": (54, 0)}
LOST_SHARE = 0.39                 # 第一版里，失败分支花掉的钱占全部费用的比例
# 把互相矛盾的资料直接交给模型，各问 5 遍：（问题，资料，只给正文时[答新规, 答旧说法]，带性质日期和规则时[答新规, 答旧说法]）
CLASH = [
    ("现在申请 VPN，批了之后多久能开通？", ["D12", "D03", "D04"], (5, 0), (5, 0)),
    ("笔记本电脑用满几年可以申请换新？", ["D12", "D02"], (2, 1), (5, 0)),
    ("实习生能申请 VPN 吗？", ["D13", "D03", "D04"], (0, 2), (5, 0)),
]
# 示意：按一次真实任务整理的四个子问题和检索员交回的结果，第三个分支设成超时
SAMPLE = [
    {"task": "新员工的域账号怎么开通", "ok": True, "found": "人力资源部在入职前提交开通单，IT 服务台 1 个工作日内开通（D01）", "error": ""},
    {"task": "新员工的电脑怎么领", "ok": True, "found": "入职当天到行政前台领取，核对资产编号并签字（D01）", "error": ""},
    {"task": "新员工的 VPN 怎么申请", "ok": False, "found": "", "error": "检索服务超时"},
    {"task": "项目资料库权限怎么申请", "ok": True, "found": "由资料库负责人审批（D05）", "error": ""},
]


if __name__ == "__main__":
    print("一　资料库里搜一次能拿到什么")
    for number, needed in ((2, ["D04"]), (4, ["D01", "D04", "D05"])):
        found = [result["id"] for result in search(QUESTIONS[number]["ask"])]
        print(f"{QUESTIONS[number]['ask']}")
        print(f"　搜到 {'、'.join(found)}；回答它要用 {'、'.join(needed)}，搜到了其中 {sum(doc_id in found for doc_id in needed)} 份")

    print("\n二　录下来的结果：一个 Agent 和一组 Agent")
    print("说对的事实　请求次数　输入 token　耗时　　　费用（美分）　做法")
    for scope, rows in RUNS.items():
        base = rows["单个 Agent"]
        for label, (hit, total, requests, tokens, output, seconds, cents) in rows.items():
            versus = "" if label == "单个 Agent" else f"（费用是单个的 {cents / base[6]:.1f} 倍，耗时 {seconds / base[5]:.1f} 倍）"
            print(f"{hit:>3} / {total:<3}　　{requests:>5.1f}　　{tokens:>8}　　{seconds:>5.1f} 秒　{cents:>8.4f}　　　{scope}问题，{label}{versus}")

    print("\n三　检索分支的去向，和失败的分支怎么交给汇总")
    for label, (sent, failed) in BRANCHES.items():
        print(f"{label}：派出 {sent} 个分支，失败 {failed} 个（{failed / sent:.0%}）")
    print(f"第一版里，失败的分支花掉了全部费用的 {LOST_SHARE:.0%}")
    for keep in (False, True):
        print(f"{'留下失败的记录' if keep else '丢掉失败的分支'}，汇总看到的是：")
        for line in merge(SAMPLE, keep).splitlines():
            print("　" + line)

    print("\n四　资料互相矛盾")
    kept, dropped = current(["D12", "D03", "D04"])
    print(f"程序先筛一遍：D12、D03、D04 里，去掉 {'、'.join(dropped)}（{DOCS[dropped[0]]['title']}，有更新的版本），留下 {'、'.join(kept)}")
    kept, dropped = current(["D12", "D02"])
    print(f"D12、D02 不是同一份制度的两个版本，程序去掉 {len(dropped)} 份，剩下的矛盾要交给模型")
    print("把矛盾的资料交给模型，各问 5 遍：")
    for ask, sources, plain, ruled in CLASH:
        print(f"　只给正文：答新规 {plain[0]}、答旧说法 {plain[1]}、两头都提 {5 - sum(plain)}　｜带性质、日期和规则：答新规 {ruled[0]}、答旧说法 {ruled[1]}　｜{ask}")
