"""在真实模型上做第 07 章的实验。

有密钥：调用模型，并把原始响应存进 rec07.json。
没密钥：读 rec07.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com ，换成任何兼容 OpenAI 接口的服务都行。
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from ch06 import CHUNKS
from ch07 import squeeze, tenure, verify

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec07.json")

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "calls": []}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec07.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")
position = 0


def send(body):
    request = urllib.request.Request(
        BASE + "/chat/completions",
        data=json.dumps(body).encode("utf8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY},
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")


def chat_all(batch, **options):
    """一批请求一起发，按原来的顺序返回模型回复的文字。"""
    global position
    bodies = []
    for messages in batch:
        body = {"model": MODEL, "messages": messages, "max_tokens": 500, **options}
        if "deepseek" in BASE:
            body["thinking"] = {"type": "disabled"}
        bodies.append(body)
    if KEY:
        with ThreadPoolExecutor(8) as pool:
            replies = list(pool.map(send, bodies))
        tape["calls"].extend(replies)
    else:
        replies = tape["calls"][position:position + len(bodies)]
        position += len(bodies)
    return [(reply["choices"][0]["message"]["content"] or "").strip() for reply in replies]


TEXT = {name: f"{path}\n{text}" for name, path, text in CHUNKS}
TODAY = date(2026, 12, 24)
OLD = "员工休假管理办法（HR-2025-003） > 年假 > 天数\n入职满 1 年不满 10 年的员工，每年享有 5 天带薪年假。入职满 10 年的员工，每年 10 天。入职不满 1 年的员工没有年假。"
STRICT = f"""你是公司制度问答助手。今天是 {TODAY}。只根据资料回答，回答不超过三句话。
资料里没有写到的内容，不要用常识或法律规定补充，直接说“资料里没有这方面的规定”，并建议联系人事部门。"""
NAIVE = "你是公司的 HR 助手，请专业、完整地回答员工的问题。"


def materials(names):
    return "\n\n".join(f"[{number}] {TEXT[name] if name in TEXT else name}" for number, name in enumerate(names, 1))


def request(system, names, question, extra=""):
    return [{"role": "system", "content": f"{system}\n\n资料：\n{materials(names)}{extra}"},
            {"role": "user", "content": question}]


def naive_request(names, question):
    """最常见的随手写法：一句人设，资料贴在问题后面。"""
    return [{"role": "system", "content": NAIVE},
            {"role": "user", "content": f"{question}\n\n参考资料：\n{materials(names)}"}]


def one_line(text, limit=90):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit] + "……"


# 实验一：问题和指令都不变，只换资料
question = "我入职两年了，今年有几天年假？"
old, new = chat_all([request(STRICT, [OLD], question), request(STRICT, ["c01"], question)], temperature=0)
print("实验一　问题和指令不变，只换资料")
print(f"问：{question}")
print(f"给旧版条款　答：{one_line(old)}")
print(f"给现行条款　答：{one_line(new)}")

# 实验二：资料是对的，同一个问题问 10 遍
question = "我工作十二年了，去年 3 月跳槽来咱们公司，今年有几天年假？"
ENDING = "\n回答的最后另起一行，写“结论：N 天”。没有年假写“结论：0 天”。"
LEAVE = ["c01", "c02", "c03"]


def conclusions(replies):
    found = [re.search(r"结论：\s*(\d+)\s*天", reply) for reply in replies]
    days = [match.group(1) + " 天" if match else "没给结论" for match in found]
    return "，".join(f"{day} × {days.count(day)}" for day in sorted(set(days), key=lambda d: (-days.count(d), d)))


years, months = tenure(date(2025, 3, 10), TODAY)
PROFILE = f"\n\n员工档案（来自人事系统）：入职日期 2025-03-10，到今天在本公司满 {years} 年 {months} 个月。"
plain = chat_all([request(STRICT + ENDING, LEAVE, question)] * 10)
hinted = chat_all([request(STRICT + ENDING + "\n制度里的“入职”都指进入本公司，和之前的工作年限无关。", LEAVE, question)] * 10)
profiled = chat_all([request(STRICT + ENDING, LEAVE, question, PROFILE)] * 10)
print(f"\n实验二　资料是对的，同一个问题问 10 遍\n问：{question}")
print(f"原样　　　　　　　　{conclusions(plain)}")
print(f"提示词里加一句解释　{conclusions(hinted)}")
print(f"程序算好司龄交给它　{conclusions(profiled)}")
for days in ("15", "0"):
    wrong = min((reply for reply in plain if re.search(rf"结论：\s*{days}\s*天", reply)), key=len, default="")
    print(f"原样问时答 {days} 天的一条：{one_line(wrong, 140)}")

# 实验三：资料里没有答案的问题，和资料里有答案的问题
MISSING = [("周末加班的加班费是几倍工资？", ["c05", "c30"]),
           ("没休完的年假能折算成工资吗？", LEAVE),
           ("请病假期间工资怎么发？", ["c04", "c06"]),
           ("直系亲属去世可以请几天假？", ["c06", "c07", "c04"]),
           ("试用期最长可以是多久？公司能延长吗？", ["c33", "c34"])]
PRESENT = [("我入职两年了，今年有几天年假？", LEAVE, "10天"),
           ("我是经理，去成都出差一晚最多报多少？", ["c13", "c14"], "450"),
           ("我这个月第三次迟到了，只晚了 20 分钟，会怎么处理？", ["c09", "c08"], "半天事假"),
           ("我还在试用期，想走的话要提前多久说？", ["c34", "c33"], "3天"),
           ("我是 2025 年 12 月 30 日入职的，现在有几天年假？", LEAVE, "没有年假")]
OUTSIDE = r"劳动法|劳动合同法|条例|国家规定|法律规定|法定|200%|300%|[23] ?倍|两倍|三倍|一般来说|通常"
print("\n实验三　每个问题问 3 遍。左边 5 个问题资料里没有答案，右边 5 个有")
print("提示词　　没答案的题里用了资料以外的内容　有答案的题里答对了　平均字数")
for name in ("随意的", "严格的"):
    build = naive_request if name == "随意的" else lambda names, q: request(STRICT, names, q)
    missing = chat_all([build(names, q) for q, names in MISSING for _ in range(3)])
    present = chat_all([build(names, q) for q, names, _ in PRESENT for _ in range(3)])
    outside = sum(bool(re.search(OUTSIDE, reply)) for reply in missing)
    answered = sum(key in squeeze(reply) for (_, _, key), reply in zip([p for p in PRESENT for _ in range(3)], present))
    length = sum(len(reply) for reply in missing + present) // 30
    print(f"{name}　　{outside:>2} / 15　　　　　　　　　　　　　{answered:>2} / 15　　　　　　{length:>4}")
    if name == "随意的":
        sample = " ".join(next(reply for reply in missing[12:] + missing if re.search(OUTSIDE, reply)).split())
        start = max(0, re.search(OUTSIDE, sample).start() - 30)
        print(f"　其中一条（节选）：……{sample[start:start + 110]}……")
    else:
        for (q, _, key), reply in zip([p for p in PRESENT for _ in range(3)], present):
            if key not in squeeze(reply):
                print(f"　该答没答出：{q}　→　{one_line(reply, 80)}")

# 实验四：让模型给出处，程序核对
CITE = """\n\n只输出一个 JSON 对象：{"answer": "给员工的回答", "citations": [{"id": 资料编号, "quote": "从这份资料里原样抄下来、能支持回答的一句话"}]}
资料里没有依据时，citations 为空数组。"""
print("\n实验四　要求模型给出处，程序核对每一句引文是否真的在资料里")
cases = [(q, names) for q, names in MISSING] + [(q, names) for q, names, _ in PRESENT] + [(question, LEAVE)]
for name in ("随意的", "严格的"):
    if name == "随意的":
        batch = [[{"role": "system", "content": NAIVE + CITE}, naive_request(names, q)[1]] for q, names in cases]
    else:
        batch = [request(STRICT + CITE, names, q) for q, names in cases]
    replies = chat_all(batch,
                       temperature=0, response_format={"type": "json_object"})
    results = [verify(reply, {i: TEXT[n] for i, n in enumerate(names, 1)}) for reply, (_, names) in zip(replies, cases)]
    print(f"{name}提示词　没有答案的 5 题拦下 {sum(not ok for ok, _ in results[:5])} 题，"
          f"有答案的 5 题通过 {sum(ok for ok, _ in results[5:10])} 题")
    for (q, _), reply, (ok, reason) in zip(cases, replies, results):
        print(f"　{'通过' if ok else '拦下'}　{q}　{'' if ok else '（' + reason + '）'}")
    if name == "严格的":
        print("最后一题的原始回答：" + " ".join(replies[-1].split()))
    else:
        slipped = [reply for reply, (ok, _) in zip(replies[:5], results[:5]) if ok]
        if slipped:
            print("没有答案却通过了核对的一条：" + one_line(max(slipped, key=len), 330))

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['calls'])} 次响应存进 {RECORD.name}")
