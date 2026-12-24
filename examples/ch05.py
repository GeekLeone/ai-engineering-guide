"""把几份制度切块、入库、更新。不联网，不调用模型。"""
import hashlib
import re

LEAVE_V2 = """# 员工休假管理办法
版本：v2　生效日期：2025-01-01　适用范围：全体员工

## 第一章 年假
### 1.1 天数
入职满 1 年不满 10 年的员工，每年享有 5 天带薪年假。入职满 10 年的员工，每年 10 天。入职不满 1 年的员工没有年假。
### 1.2 申请流程
须提前 3 个工作日提交申请，由直属主管审批。超过 5 天的，须提前 10 个工作日申请。
### 1.3 结转
当年未休完的年假不得结转，年底作废。

## 第二章 病假
### 2.1 申请流程
须在当天上午 10 点前告知直属主管，返岗后 2 个工作日内补交医院证明。

## 第三章 调休
### 3.1 加班调休
工作日加班不安排调休，按规定支付加班费。休息日加班的，可以申请等时长调休，须在 3 个月内休完。
"""

# v3 只改了两处：年假天数从 5 天改成 10 天，未休完的年假可以结转。
LEAVE_V3 = (LEAVE_V2.replace("版本：v2　生效日期：2025-01-01", "版本：v3　生效日期：2026-12-01")
            .replace("每年享有 5 天带薪年假。入职满 10 年的员工，每年 10 天。", "每年享有 10 天带薪年假。入职满 10 年的员工，每年 15 天。")
            .replace("当年未休完的年假不得结转，年底作废。", "当年未休完的年假可以结转到次年 3 月 31 日，逾期作废。"))

TRAVEL = """# 差旅费用报销标准
版本：v1　生效日期：2026-03-01　适用范围：全体员工

## 第一章 住宿
### 1.1 住宿标准
住宿费按出差城市和职级实行上限管理，超出部分由个人承担。下表单位为元每晚。

| 职级 | 一线城市 | 省会城市 | 其他城市 |
|---|---|---|---|
| 总监及以上 | 800 | 600 | 450 |
| 经理 | 600 | 450 | 350 |
| 普通员工 | 450 | 350 | 280 |

一线城市指北京、上海、广州、深圳。
### 1.2 申请流程
须提前 2 个工作日提交申请，由部门负责人审批。未经审批的费用不予报销。

## 第二章 交通
### 2.1 交通标准
乘坐高铁的，经理及以下职级报销二等座，总监及以上报销一等座。单程超过 5 小时的可以改乘飞机经济舱。
"""

RD = """# 研发中心加班调休细则
版本：v1　生效日期：2026-06-01　适用范围：研发中心

## 第一章 发布周
### 1.1 加班调休
研发中心员工在版本发布周内，工作日加班满 3 小时的，可以申请半天调休，须在发布结束后 1 个月内休完。
"""


def fixed_chunks(text, size):
    """最省事的切法：不看内容，每 size 个字切一刀。"""
    return [text[i:i + size] for i in range(0, len(text), size)]


def parse(text):
    """按标题切。返回这份文档的元数据，以及一组块；每块记着自己在哪一级标题下面。"""
    lines = text.strip().split("\n")
    meta = dict(item.split("：") for item in lines[1].split("　"))
    meta["文档"] = lines[0][2:]
    chunks, path, body = [], [], []

    def flush():
        if "".join(body).strip():
            chunks.append({"path": " > ".join([meta["文档"]] + path), "text": "\n".join(body).strip()})
        body.clear()

    for line in lines[2:]:
        heading = re.match(r"(#{2,3}) (.+)", line)
        if heading:
            flush()
            path[len(heading.group(1)) - 2:] = [heading.group(2)]
        else:
            body.append(line)
    flush()
    return meta, chunks


def add(index, text):
    """把一份文档放进索引。同名文档的旧版本不删，只记下它到哪天为止有效。"""
    meta, chunks = parse(text)
    seen = {record["hash"] for record in index if record["doc"] == meta["文档"]}
    for record in index:
        if record["doc"] == meta["文档"] and record["until"] is None:
            record["until"] = meta["生效日期"]
    changed = 0
    for chunk in chunks:
        digest = hashlib.md5((chunk["path"] + chunk["text"]).encode("utf8")).hexdigest()
        changed += digest not in seen
        index.append({"doc": meta["文档"], "version": meta["版本"], "since": meta["生效日期"], "until": None,
                      "scope": meta["适用范围"], "path": chunk["path"], "text": chunk["text"], "hash": digest})
    return len(chunks), changed


def pairs(text):
    """一段话里所有相邻的两个字。"""
    text = re.sub(r"\s", "", text)
    return {text[i:i + 2] for i in range(len(text) - 1)}


def score(question, text):
    """问题和这段文字有多少相同的两字组合。检索的正经做法在第 06 章，这里先用最笨的。"""
    return len(pairs(question) & pairs(text))


def search(index, question, today, department, version=None, top=3):
    """默认只找今天有效、并且适用于这个部门的块。指定 version 时按版本号找。"""
    found = []
    for record in index:
        if record["scope"] not in ("全体员工", department):
            continue
        if version:
            if record["version"] != version:
                continue
        elif not (record["since"] <= today and (record["until"] is None or today < record["until"])):
            continue
        found.append(record)
    found.sort(key=lambda record: -score(question, record["path"] + record["text"]))
    return found[:top]


if __name__ == "__main__":
    print("一　每 80 个字切一刀，住宿标准那张表被切成了这样：")
    for number, chunk in enumerate(fixed_chunks(TRAVEL, 80)):
        if "|" in chunk:
            print(f"--- 第 {number} 块 ---\n{chunk}")

    print("\n二　按标题切，同一张表在这一块里：")
    meta, chunks = parse(TRAVEL)
    print(f"{meta['文档']}切成 {len(chunks)} 块，元数据 {meta}")
    print(f"[{chunks[0]['path']}]\n{chunks[0]['text']}")

    print("\n三　入库，然后更新休假办法")
    index = []
    for name, text in (("休假办法 v2", LEAVE_V2), ("差旅标准 v1", TRAVEL), ("研发细则 v1", RD)):
        total, changed = add(index, text)
        print(f"{name}　{total} 块，内容是新的 {changed} 块")
    total, changed = add(index, LEAVE_V3)
    print(f"休假办法 v3　{total} 块，内容是新的 {changed} 块，其余 {total - changed} 块和旧版一字不差")
    print(f"索引里一共 {len(index)} 块，其中休假办法 v2 的 {sum(r['version'] == 'v2' for r in index)} 块还在")

    print("\n四　同一个问题：我入职两年，今年有几天年假？")
    question = "我入职两年，今年有几天年假？"
    for label, options in (("今天是 2026-12-24", {"today": "2026-12-24"}),
                           ("今天是 2026-11-15", {"today": "2026-11-15"}),
                           ("指定查 v2", {"today": "2026-12-24", "version": "v2"})):
        best = search(index, question, department="市场部", **options)[0]
        print(f"{label}　→ {best['version']}　{best['text'][:30]}")

    print("\n五　同一个问题：工作日加班 3 小时可以调休吗？")
    for department in ("市场部", "研发中心"):
        hits = search(index, "工作日加班 3 小时可以调休吗？", "2026-12-24", department, top=2)
        print(f"{department}　→ " + "；".join(hit["path"] for hit in hits))
    assert len(index) == 14 and changed == 2
