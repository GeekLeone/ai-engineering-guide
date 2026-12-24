"""同一批问题，分别用关键词、向量、混合三种办法检索，看各自找到了什么、漏了什么。
不联网，不调用模型。向量是用 bge-small-zh-v1.5 提前算好的，存在 vec06.json 里。"""
import json
import math
import re
import urllib.request
from pathlib import Path

# 资料库：34 块。每项是（块编号，所在位置，正文）。位置的第一段是文件名和文号。
CHUNKS = [
    ("c01", "员工休假管理办法（HR-2026-017） > 年假 > 天数", "入职满 1 年不满 10 年的员工，每年享有 10 天带薪年假。入职满 10 年的员工，每年 15 天。入职不满 1 年的员工没有年假。"),
    ("c02", "员工休假管理办法（HR-2026-017） > 年假 > 申请流程", "须提前 3 个工作日提交申请，由直属主管审批。超过 5 天的，须提前 10 个工作日申请。"),
    ("c03", "员工休假管理办法（HR-2026-017） > 年假 > 结转", "当年未休完的年假可以结转到次年 3 月 31 日，逾期作废。"),
    ("c04", "员工休假管理办法（HR-2026-017） > 病假 > 申请流程", "须在当天上午 10 点前告知直属主管，返岗后 2 个工作日内补交医院证明。"),
    ("c05", "员工休假管理办法（HR-2026-017） > 调休 > 加班调休", "工作日加班不安排调休，按规定支付加班费。休息日加班的，可以申请等时长调休，须在 3 个月内休完。"),
    ("c06", "员工休假管理办法（HR-2026-017） > 护理假", "员工的父母或配偶住院期间需要陪护的，凭医院证明每年可以请 5 天护理假，工资照发。"),
    ("c07", "员工休假管理办法（HR-2026-017） > 婚假与产假", "婚假 3 天。产假 158 天，陪产假 15 天。须提前 30 天告知直属主管并提交证明材料。"),
    ("c08", "考勤与打卡管理规定（HR-2026-071） > 打卡", "工作日上午 9:30 前、下午 18:00 后各打卡一次。漏打卡的可以申请补卡，每月有 3 次补卡机会。"),
    ("c09", "考勤与打卡管理规定（HR-2026-071） > 迟到", "迟到 30 分钟以内的，每月前 2 次不扣款。超过 30 分钟或当月第 3 次起，按半天事假处理。"),
    ("c10", "考勤与打卡管理规定（HR-2026-071） > 远程办公", "每周可以申请 1 天居家办公，须提前一天在系统里登记，由直属主管批准。"),
    ("c11", "实习生管理办法（HR-2025-017） > 补贴", "实习生每天补贴 200 元，按实际出勤天数发放，每月 10 日发上月的。"),
    ("c12", "实习生管理办法（HR-2025-017） > 转正", "实习满 3 个月，经部门评估合格的，可以转为正式员工，实习期计入工龄。"),
    ("c13", "差旅费用报销标准（FIN-2026-004） > 住宿 > 住宿标准", "住宿费按出差城市和职级实行上限管理，超出部分由个人承担。下表单位为元每晚。\n| 职级 | 一线城市 | 省会城市 | 其他城市 |\n|---|---|---|---|\n| 总监及以上 | 800 | 600 | 450 |\n| 经理 | 600 | 450 | 350 |\n| 普通员工 | 450 | 350 | 280 |\n一线城市指北京、上海、广州、深圳。"),
    ("c14", "差旅费用报销标准（FIN-2026-004） > 住宿 > 申请流程", "须提前 2 个工作日提交申请，由部门负责人审批。未经审批的费用不予报销。"),
    ("c15", "差旅费用报销标准（FIN-2026-004） > 交通 > 城际交通", "乘坐高铁的，经理及以下职级报销二等座，总监及以上报销一等座。单程超过 5 小时的可以改乘飞机经济舱。"),
    ("c16", "差旅费用报销标准（FIN-2026-004） > 交通 > 市内交通", "出差期间的市内交通优先乘坐公共交通。乘坐出租车或网约车的，单日上限 150 元，凭行程单报销。"),
    ("c17", "差旅费用报销标准（FIN-2026-004） > 餐补", "出差期间每天餐费补助 100 元，包干使用，不需要发票。"),
    ("c18", "费用报销管理办法（FIN-2026-012） > 时限", "费用发生后 30 天内提交报销，逾期须部门负责人说明原因。跨年度的费用最迟在次年 1 月 15 日前提交。"),
    ("c19", "费用报销管理办法（FIN-2026-012） > 票据", "报销须提供增值税发票，抬头为公司全称。单张 1000 元以上的，须附付款记录。"),
    ("c20", "费用报销管理办法（FIN-2026-012） > 审批权限", "5000 元以内由部门负责人审批，5000 元以上须财务总监加签。"),
    ("c21", "费用报销管理办法（FIN-2026-012） > 团队活动", "部门团队活动经费为每人每季度 300 元，当季有效，不累计。"),
    ("c22", "办公设备管理规定（IT-2026-003） > 领用", "新员工入职当天领取笔记本电脑一台。显示器、键盘和鼠标按需在服务台登记领取。"),
    ("c23", "办公设备管理规定（IT-2026-003） > 故障报修", "终端设备出现故障的，在服务台提交报修单。硬件故障 2 个工作日内修复，或者更换备用机。"),
    ("c24", "办公设备管理规定（IT-2026-003） > 更换周期", "笔记本电脑使用满 4 年可以申请更换，旧设备交回服务台。"),
    ("c25", "办公设备管理规定（IT-2026-003） > 离职归还", "离职前须归还全部设备。设备丢失或人为损坏的，按折旧后的价格赔偿。"),
    ("c26", "信息安全管理规定（IT-SEC-009） > 账号与密码", "账号密码每 90 天更换一次，长度不少于 12 位。连续输错 5 次，账号锁定 30 分钟。"),
    ("c27", "信息安全管理规定（IT-SEC-009） > 文件外发", "含客户信息的文件不得通过个人邮箱或即时通讯工具外发。确需外发的，须部门负责人审批并加密。"),
    ("c28", "信息安全管理规定（IT-SEC-009） > 远程接入", "在公司以外访问内部系统须使用 VPN，并开启双重验证。"),
    ("c29", "信息安全管理规定（IT-SEC-009） > 软件安装", "不得安装未经信息安全部批准的软件。需要的软件在软件中心申请，1 个工作日内答复。"),
    ("c30", "研发中心加班调休细则（RD-2026-001） > 发布周", "研发中心员工在版本发布周内，工作日加班满 3 小时的，可以申请半天调休，须在发布结束后 1 个月内休完。"),
    ("c31", "培训与发展管理办法（HR-2026-020） > 培训经费", "每人每年培训经费 3000 元，可以用于外部课程和职业资格考试的报名费，须提前申请。"),
    ("c32", "培训与发展管理办法（HR-2026-020） > 服务期", "公司出资超过 10000 元的培训，须签订 1 年服务期协议，提前离职的按比例退还。"),
    ("c33", "入职与离职管理办法（HR-2026-008） > 试用期", "试用期 3 个月，试用期工资为转正工资的 90%。"),
    ("c34", "入职与离职管理办法（HR-2026-008） > 离职", "离职须提前 30 天提出书面申请，试用期内提前 3 天。"),
]

# 测试题：（类别，问题，哪些块算找对了）。答案是人对着资料标的。
QUESTIONS = [
    ("编号", "HR-2026-071 讲的是什么", {"c08", "c09", "c10"}),
    ("编号", "帮我找一下 HR-2026-017", {"c01", "c02", "c03", "c04", "c05", "c06", "c07"}),
    ("编号", "HR-2025-017 这份文件是管什么的", {"c11", "c12"}),
    ("编号", "FIN-2026-012 对发票有什么要求", {"c19"}),
    ("编号", "IT-SEC-009 里密码多久要换一次", {"c26"}),
    ("编号", "RD-2026-001 适用于谁", {"c30"}),
    ("换说法", "我妈住院了要人陪，能请假吗", {"c06"}),
    ("换说法", "电脑开不了机找谁", {"c23"}),
    ("换说法", "出差的时候打车钱能报吗", {"c16"}),
    ("换说法", "可以在家上班吗", {"c10"}),
    ("换说法", "想考个证，公司给钱吗", {"c31"}),
    ("换说法", "给客户的资料能用微信传吗", {"c27"}),
    ("换说法", "早上忘了刷卡怎么办", {"c08"}),
    ("普通", "入职两年有几天年假", {"c01"}),
    ("普通", "经理去上海出差住宿标准是多少", {"c13"}),
    ("普通", "试用期工资怎么算", {"c33"}),
    ("普通", "报销超过 5000 元由谁审批", {"c20"}),
    ("普通", "笔记本电脑用几年可以换新的", {"c24"}),
]


def load_vectors():
    """读提前算好的向量。本地没有这个文件时（比如在 Colab 里），从仓库下载。"""
    for place in ("vec06.json", "examples/vec06.json"):
        if Path(place).exists():
            return json.loads(Path(place).read_text(encoding="utf8"))
    url = "https://raw.githubusercontent.com/GeekLeone/ai-engineering-guide/main/examples/vec06.json"
    return json.load(urllib.request.urlopen(url, timeout=60))


def tokens(text):
    """关键词检索用的切词：字母数字连成的编号算一个词，汉字按相邻两个字切。"""
    words = re.findall(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*", text)
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        words += [run[i:i + 2] for i in range(len(run) - 1)] or [run]
    return [word.lower() for word in words]


DOCS = {name: tokens(path + " " + text) for name, path, text in CHUNKS}
AVERAGE = sum(len(words) for words in DOCS.values()) / len(DOCS)


def bm25(question, k1=1.5, b=0.75):
    """关键词检索。一个词在越少的块里出现，命中它的分量越重；块越长，同样的命中越不值钱。"""
    scores = {}
    for word in set(tokens(question)):
        containing = [name for name, words in DOCS.items() if word in words]
        if not containing:
            continue
        rarity = math.log(1 + (len(DOCS) - len(containing) + 0.5) / (len(containing) + 0.5))
        for name in containing:
            count = DOCS[name].count(word)
            length = len(DOCS[name]) / AVERAGE
            scores[name] = scores.get(name, 0) + rarity * count * (k1 + 1) / (count + k1 * (1 - b + b * length))
    return sorted(scores, key=lambda name: -scores[name])


def vector(question, vectors):
    """向量检索。向量已经归一化，两个向量对应位置相乘再加起来，就是余弦相似度。"""
    q = vectors["questions"][question]
    similarity = {name: sum(x * y for x, y in zip(q, v)) for name, v in vectors["chunks"].items()}
    return sorted(similarity, key=lambda name: -similarity[name])


def hybrid(question, vectors, k=60):
    """混合：两路各出一个排名，按名次给分再相加。两边的原始分数量纲不同，不能直接加。"""
    scores = {}
    for ranking in (bm25(question)[:10], vector(question, vectors)[:10]):
        for rank, name in enumerate(ranking, 1):
            scores[name] = scores.get(name, 0) + 1 / (k + rank)
    return sorted(scores, key=lambda name: -scores[name])


def position(ranking, gold):
    """第一个正确的块排在第几。没找到返回 0。"""
    return next((rank for rank, name in enumerate(ranking, 1) if name in gold), 0)


if __name__ == "__main__":
    vectors = load_vectors()
    methods = (("关键词", bm25), ("向量", lambda q: vector(q, vectors)), ("混合", lambda q: hybrid(q, vectors)))
    print(f"资料库 {len(CHUNKS)} 块，测试题 {len(QUESTIONS)} 道。数字是第一个正确的块排在第几，- 表示前 10 名里没有。\n")
    print("类别　　关键词　向量　混合　问题")
    table = []
    for kind, question, gold in QUESTIONS:
        places = [position(search(question)[:10], gold) for _, search in methods]
        table.append((kind, places))
        print(f"{kind:　<3}　{places[0] or '-':>4}　{places[1] or '-':>4}　{places[2] or '-':>4}　　{question}")

    print("\n前 3 名里有正确的块，算找到。每类题各找到几道：")
    for kind in ("编号", "换说法", "普通", "全部"):
        rows = [places for k, places in table if kind in (k, "全部")]
        found = [sum(0 < places[i] <= 3 for places in rows) for i in range(3)]
        print(f"{kind:　<3}　{len(rows):>2} 道　关键词 {found[0]:>2}　向量 {found[1]:>2}　混合 {found[2]:>2}")

    print("\n把范围放宽到前 10 名：")
    for i, (name, _) in enumerate(methods):
        top3 = sum(0 < places[i] <= 3 for _, places in table)
        top10 = sum(0 < places[i] <= 10 for _, places in table)
        print(f"{name}　前 3 名找到 {top3} 道，前 10 名找到 {top10} 道，有 {top10 - top3} 道是找回来了但排得靠后")
