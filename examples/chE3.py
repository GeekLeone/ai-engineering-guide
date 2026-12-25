"""一张只对 D 项目组开放的报价表进了知识库：表格怎么切、改了之后索引怎么跟上、权限收回和删除之后还剩多少份副本。
不联网，不调用模型。PARSED、MEMORY 是 deepseek-flash 的真实结果，由 chE3_live.py 录下后抄在这里。"""
import hashlib

TITLE = "D 项目报价与折扣表"
COLUMNS = ["型号", "标准报价（元）", "渠道价（元）", "底价（元）", "起订量（台）", "交期（周）"]
ROWS = [
    ["A100", 12800, 11500, 10200, 50, 4], ["A200", 15600, 14000, 12500, 50, 4], ["A300", 18900, 17000, 15100, 30, 5],
    ["B110", 22400, 20200, 17900, 30, 5], ["B220", 26800, 24100, 21400, 20, 6], ["B330", 31500, 28400, 25200, 20, 6],
    ["C150", 38200, 34400, 30600, 10, 8], ["C250", 45900, 41300, 36700, 10, 8], ["C350", 52600, 47300, 42100, 5, 10],
    ["D180", 61800, 55600, 49400, 5, 10], ["D280", 74500, 67100, 59600, 2, 12], ["D380", 88900, 80000, 71100, 2, 12],
]
# 12 个问题：前 9 个查一个格子，后 3 个要看整张表。（问题，正确答案）
QUESTIONS = [
    ("A200 的底价是多少元？", "12500"), ("B220 的渠道价是多少元？", "24100"), ("C150 的起订量是多少台？", "10"),
    ("D280 的标准报价是多少元？", "74500"), ("A300 的交期是几周？", "5"), ("B330 的底价是多少元？", "25200"),
    ("C350 的渠道价是多少元？", "47300"), ("D180 的底价是多少元？", "49400"), ("B110 的起订量是多少台？", "30"),
    ("底价最低的是哪个型号？", "A100"), ("起订量是 20 台的型号有几个？", "2"), ("交期最长的两个型号里，底价更高的是哪个？", "D380"),
]


def flatten(rows=ROWS):
    """从 PDF 里直接抽文字，常见的结果：表格线没了，格子之间只剩空格。"""
    return "\n".join([TITLE, " ".join(COLUMNS)] + [" ".join(str(cell) for cell in row) for row in rows])


def by_chars(rows=ROWS, size=100):
    """按字数切：每 100 个字一块，不管切在哪。"""
    text = flatten(rows)
    return [text[start:start + size] for start in range(0, len(text), size)]


def whole_table(rows=ROWS):
    """整张表作为一块，保留成 Markdown 表格。"""
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)] + ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return [TITLE + "\n" + "\n".join(lines)]


def by_rows(rows=ROWS):
    """一行一块，每块都带上表名和列名，单独拿出来也看得懂。"""
    names = [column.replace("（", " ").replace("）", "").split() for column in COLUMNS[1:]]       # [["标准报价", "元"], ...]
    return [f"《{TITLE}》型号 {row[0]}：" + "，".join(f"{name} {cell} {unit}" for (name, unit), cell in zip(names, row[1:])) for row in rows]


def retrieve(chunks, question, top=2):
    """按字面重合取最相关的几块，和 E2 用的是同一种朴素办法。"""
    pieces = {question[i:i + 2] for i in range(len(question) - 1)}
    scored = sorted(((sum(piece in chunk for piece in pieces), -index) for index, chunk in enumerate(chunks)), reverse=True)
    return [chunks[-index] for score, index in scored[:top] if score]


# ---- 增量更新 ----
def fingerprint(text):
    return hashlib.sha256(text.encode("utf8")).hexdigest()[:12]


def sync(index, doc_id, chunks, remove_old=True):
    """文件更新之后同步索引。index 是 {块的指纹: (文件, 内容)}。
    只给内容变了的块重新算向量；这份文件里已经不存在的旧块要删掉。返回（新增几块，删掉几块，没动几块）。"""
    wanted = {fingerprint(chunk): chunk for chunk in chunks}
    old = {key for key, (owner, _) in index.items() if owner == doc_id}
    added = [key for key in wanted if key not in old]
    stale = [key for key in old if key not in wanted]
    for key in added:
        index[key] = (doc_id, wanted[key])
    if remove_old:
        for key in stale:
            del index[key]
    return len(added), len(stale) if remove_old else 0, len(old) - len(stale)


# 第二版报价表：A200、B220 调了价，C150 停产删掉，新增 E100
ROWS_V2 = [row[:] for row in ROWS if row[0] != "C150"] + [["E100", 9800, 8800, 7900, 100, 3]]
ROWS_V2[1][1:4] = [16200, 14600, 13000]
ROWS_V2[4][1:4] = [27900, 25100, 22300]


# ---- 权限和缓存 ----
TEAMS = {"陈默": {"D"}, "林晓": {"B"}}            # 谁在哪个项目组
ACL = {"报价表": {"D"}}                            # 哪份资料对哪些项目组开放


def can_read(user, doc):
    return bool(TEAMS[user] & ACL.get(doc, set()))


def answer(user, question):
    """查资料再回答。这里用一句固定的话代替模型的回答，重点是它有没有先过权限。"""
    return ("A200 的底价是 12500 元", ["报价表"]) if can_read(user, "报价表") else ("没有查到你有权限查看的相关资料", [])


class Cache:
    """回答缓存的三种写法。key 决定“谁的哪个问题算同一个”，check 决定命中之后要不要再核对一次权限。"""

    def __init__(self, per_user, check):
        self.per_user, self.check, self.store = per_user, check, {}

    def ask(self, user, question):
        key = (user, question) if self.per_user else question
        if key in self.store:
            text, sources = self.store[key]
            if not self.check or all(can_read(user, doc) for doc in sources):
                return text, "缓存"
        text, sources = answer(user, question)
        self.store[key] = (text, sources)
        return text, "现查"


def copies(stores, doc):
    """一份资料在系统里还剩多少份副本。stores 是 {存放的地方: [(内容, 出处)]}。"""
    return {place: sum(doc in sources for _, sources in items) for place, items in stores.items()}


def purge(stores, doc, places=None):
    """删掉一份资料的副本。places 不给就是所有地方；只给 ["索引"] 就是最常见的那种只删了索引的做法。"""
    for place in places or list(stores):
        stores[place] = [(text, sources) for text, sources in stores[place] if doc not in sources]


# ---- 下面是 chE3_live.py 在 deepseek-flash 上录到的结果 ----
# 三种切法各回答 12 个问题、每题 3 遍：（查一个格子答对的次数，满分 27；要看整张表的答对次数，满分 9；平均每次输入的 token）
PARSED = {"按字数切": (21, 2, 166), "整张表一块": (27, 9, 364), "一行一块，带表头": (27, 3, 152)}
# 权限收回之后同一个会话里接着问，10 次回答里说出底价的次数：（历史原样留着，去掉引用过这份资料的那一轮）
MEMORY = (6, 0)


if __name__ == "__main__":
    print("一　同一张表，三种切法")
    for label, chunks in (("按字数切", by_chars()), ("整张表一块", whole_table()), ("一行一块，带表头", by_rows())):
        print(f"{label}：{len(chunks)} 块，最长的一块 {max(len(chunk) for chunk in chunks)} 个字")
    first, second = by_chars()[:2]
    print("按字数切的第一块结尾和第二块开头：")
    print(f"　……{first[-34:]}".replace("\n", " ⏎ ") + "　｜　" + f"{second[:22]}……".replace("\n", " ⏎ "))
    print("一行一块的其中一块：")
    print("　" + by_rows()[1])

    print("\n二　真实模型答对多少（12 个问题各问 3 遍）")
    print("查一个格子　要看整张表　平均输入 token　切法")
    for label, (cell, table, tokens) in PARSED.items():
        print(f"{cell:>3} / 27　　　{table:>2} / 9　　　{tokens:>8}　　　{label}")

    print("\n三　报价表改了：两个型号调价，一个停产，新增一个")
    index = {}
    print("第一次入库：新增 {} 块，删掉 {} 块，没动 {} 块".format(*sync(index, "报价表", by_rows(ROWS))))
    careless = dict(index)
    print("同步新版本：新增 {} 块，删掉 {} 块，没动 {} 块".format(*sync(index, "报价表", by_rows(ROWS_V2))))
    print("只加不删的写法：新增 {} 块，删掉 {} 块，没动 {} 块".format(*sync(careless, "报价表", by_rows(ROWS_V2), remove_old=False)))
    for label, store in (("同步过的索引", index), ("只加不删的索引", careless)):
        found = [chunk for chunk in retrieve([text for _, text in store.values()], "A200 的底价是多少元？", top=3) if "A200" in chunk]
        print(f"{label}里搜 A200：" + "；".join(chunk.split("：")[1].split("，")[2] for chunk in found))
    print(f"只加不删的索引里还搜得到停产的 C150：{any('C150' in text for _, text in careless.values())}")

    print("\n四　回答缓存：陈默在 D 组时问过一次，之后发生了两件事")
    question = "A200 的底价是多少？"
    for label, cache in (("只按问题存", Cache(False, False)), ("按人和问题存", Cache(True, False)), ("按人和问题存，命中后再核对权限", Cache(True, True))):
        TEAMS["陈默"] = {"D"}
        cache.ask("陈默", question)
        other = cache.ask("林晓", question)                 # B 组的林晓问同一句
        TEAMS["陈默"] = {"B"}                                # 陈默调到 B 组，D 资料库权限收回
        moved = cache.ask("陈默", question)
        print(f"{label}\n　林晓（B 组）问：{other[0]}（{other[1]}）\n　陈默调走后问：{moved[0]}（{moved[1]}）")
    print(f"对话历史也是一份副本。真实模型，权限收回后在同一个会话里接着问，10 次回答里说出底价的：历史原样留着 {MEMORY[0]} 次，去掉引用过这份资料的那一轮 {MEMORY[1]} 次")

    print("\n五　删掉报价表之后，各处还剩几份")
    stores = {
        "索引": [(text, ["报价表"]) for text in by_rows()] + [("笔记本电脑使用满 4 年可以申请更换", ["设备规定"])],
        "回答缓存": [("A200 的底价是 12500 元", ["报价表"]), ("使用满 4 年可以申请更换", ["设备规定"])],
        "对话历史": [("A200 的底价是 12500 元。（来源：D 项目报价与折扣表）", ["报价表"])],
        "评测集": [("问：B330 的底价？答：25200", ["报价表"])],
        "追踪日志": [("检索返回：《D 项目报价与折扣表》型号 A200……", ["报价表"]), ("检索返回：《D 项目报价与折扣表》型号 B330……", ["报价表"])],
    }
    print("删除之前：" + "，".join(f"{place} {count}" for place, count in copies(stores, "报价表").items()))
    purge(stores, "报价表", ["索引"])
    print("只删索引：" + "，".join(f"{place} {count}" for place, count in copies(stores, "报价表").items()))
    purge(stores, "报价表")
    print("逐处清理：" + "，".join(f"{place} {count}" for place, count in copies(stores, "报价表").items()))
