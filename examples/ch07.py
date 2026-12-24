"""资料已经交给模型之后的三道检查：算清事实、核对引用、决定要不要把回答交给用户。
不联网，不调用模型。SAMPLES 里的回答是 deepseek-flash 真实输出的，原样抄在这里。"""
import json
import re
from datetime import date

# 这次请求里交给模型的资料，编了号
MATERIALS = {
    1: "员工休假管理办法（HR-2026-017） > 年假 > 天数\n入职满 1 年不满 10 年的员工，每年享有 10 天带薪年假。入职满 10 年的员工，每年 15 天。入职不满 1 年的员工没有年假。",
    2: "员工休假管理办法（HR-2026-017） > 年假 > 申请流程\n须提前 3 个工作日提交申请，由直属主管审批。超过 5 天的，须提前 10 个工作日申请。",
    3: "员工休假管理办法（HR-2026-017） > 年假 > 结转\n当年未休完的年假可以结转到次年 3 月 31 日，逾期作废。",
}


def tenure(joined, today):
    """在本公司满几年几个月。这种事实由程序算好交给模型，不让模型自己推。"""
    months = (today.year - joined.year) * 12 + today.month - joined.month - (today.day < joined.day)
    return months // 12, months % 12


def squeeze(text):
    """去掉空白再比较。模型抄原文时常常多一个或少一个空格。"""
    return re.sub(r"\s", "", text)


def verify(reply, materials):
    """核对模型给的引用。返回（能不能交给用户，原因）。
    模型按要求输出 {"answer": 回答, "citations": [{"id": 资料编号, "quote": 从资料里原样抄的一句}]}。"""
    try:
        data = json.loads(reply)
        answer, citations = data["answer"], data["citations"]
    except (ValueError, KeyError, TypeError):
        return False, "回答不是约定的格式"
    if not citations:
        return False, "没有给出任何引用"
    for citation in citations:
        number = str(citation.get("id", "")).strip("[] ")          # 模型有时把编号写成 "1" 或 "[1]"
        source = materials.get(int(number)) if number.isdigit() else None
        quote = squeeze(str(citation.get("quote", "")))
        if source is None:
            return False, f"引用了不存在的资料 {number}"
        if not quote or quote not in squeeze(source):
            return False, f"资料 {number} 里找不到这句话：{str(citation.get('quote', ''))[:30]}"
    return True, "引用都能在资料里找到"


def deliver(reply, materials):
    """核对通过才把回答交给用户，否则换成一句固定的话。"""
    passed, reason = verify(reply, materials)
    if passed:
        return json.loads(reply)["answer"]
    return "这个问题我在现有制度里没有找到依据，已转给人事同事，稍后回复你。"


SAMPLES = [
    ("问：入职两年有几天年假（严格的提示词）",
     '{"answer": "入职满 1 年不满 10 年的员工，每年享有 10 天带薪年假，你入职两年，今年有 10 天年假。", "citations": [{"id": "1", "quote": "入职满 1 年不满 10 年的员工，每年享有 10 天带薪年假。"}]}'),
    ("问：没休完的年假能折算成工资吗（严格的提示词）",
     '{"answer": "资料里没有这方面的规定，建议联系人事部门。", "citations": []}'),
    ("问：没休完的年假能折算成工资吗（随意的提示词）",
     '{"answer": "根据现行《员工休假管理办法》（HR-2026-017），当年未休完的年假可以结转到次年 3 月 31 日，逾期作废。办法中并未规定未休完的年假可以折算成工资，因此目前不能折算为工资。建议你在次年 3 月 31 日前合理安排休假，避免年假作废。", "citations": [{"id": "3", "quote": "当年未休完的年假可以结转到次年 3 月 31 日，逾期作废。"}]}'),
    ("第一条的引文被改了一个数字（这一条是人工改的，用来演示）",
     '{"answer": "入职满 1 年不满 10 年的员工，每年享有 10 天带薪年假，你入职两年，今年有 10 天年假。", "citations": [{"id": "1", "quote": "入职满 1 年不满 10 年的员工，每年享有 15 天带薪年假。"}]}'),
]

if __name__ == "__main__":
    print("一　司龄由程序算")
    today = date(2026, 12, 24)
    for joined in (date(2025, 3, 10), date(2025, 12, 30), date(2016, 12, 24)):
        years, months = tenure(joined, today)
        print(f"{joined} 入职，到 {today} 在本公司满 {years} 年 {months} 个月")

    print("\n二　核对引用")
    for name, reply in SAMPLES:
        passed, reason = verify(reply, MATERIALS)
        print(f"{name}\n　{'通过' if passed else '拦下'}：{reason}")

    print("\n三　交给用户的话")
    for name, reply in SAMPLES:
        print(f"{name}\n　{deliver(reply, MATERIALS)}")
