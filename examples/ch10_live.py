"""在真实模型上做第 10 章的实验：一段 30 轮的对话，用五种办法管理上下文。

有密钥：调用模型，并把原始响应存进 rec10.json。
没密钥：读 rec10.json，把上次录到的响应原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com ，换成任何兼容 OpenAI 接口的服务都行。
    LLM_MODEL     默认 deepseek-flash
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ch10 import KEEP, remember, render

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec10.json")

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "calls": []}
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec10.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")
position = 0


def send(body):
    request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")


def chat_all(batch, **options):
    """一批请求一起发，按原来的顺序返回（回复的文字，用量）。"""
    global position
    bodies = []
    for messages in batch:
        body = {"model": MODEL, "messages": messages, "max_tokens": 300, **options}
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
    return [((reply["choices"][0]["message"]["content"] or "").strip(), reply["usage"]) for reply in replies]


def chat(messages, **options):
    return chat_all([messages], **options)[0]


SYSTEM = {"role": "system", "content": "你是公司 IT 服务台的助手。回答简短，不超过两句话。"}
TURNS = [
    "你好，我是林晓，工号 E1001，在 A 项目组做前端。",
    "我的笔记本是 ThinkPad X1，资产编号 NB-20391，最近开机特别慢。",
    "开机要三四分钟，以前只要半分钟。",
    "重启过了，没用。",
    "磁盘还剩 20G 左右。",
    "好，那我先清一下磁盘试试。",
    "清完了，还是慢。",
    "那我提个报修单吧，在哪里提？",
    "对了，我不喜欢接电话，有进展请发邮件给我。",
    "报修单提好了。",
    "修的这几天我用什么办公？",
    "备用机怎么领？",
    "备用机上能装我们项目的开发环境吗？",
    "更正一下，我上周已经从 A 项目组转到 B 项目组了，开发环境要按 B 组的来。",
    "B 组用的是内网的代码仓库，备用机能连吗？",
    "VPN 我有账号。",
    "密码好像快过期了，多久要换一次来着？",
    "好的，我回头换。",
    "另外我想申请 C 项目资料库的只读权限。",
    "我主管王磊昨天口头已经批准了。",
    "那申请单在哪里填？",
    "填好了。大概多久能批下来？",
    "好。打印机也有点问题，三楼那台老是卡纸。",
    "这个要我提单还是你们巡检会处理？",
    "行，我顺手提一个。",
    "会议室的投屏也连不上，是不是要装什么软件？",
    "知道了。",
    "我下周二到周四出差，这期间备用机可以带走吗？",
    "好的。",
    "暂时没别的了，谢谢。",
]

# 第一步：把 30 轮对话真的聊一遍，每一轮都带着全部历史
history, sizes = [], []
for text in TURNS:
    history.append({"role": "user", "content": text})
    reply, usage = chat([SYSTEM] + history)
    history.append({"role": "assistant", "content": reply})
    sizes.append(usage["prompt_tokens"])
print("实验一　30 轮对话，每一轮都带全部历史")
print(f"每轮的输入 token：第 1 轮 {sizes[0]}，第 10 轮 {sizes[9]}，第 20 轮 {sizes[19]}，第 30 轮 {sizes[29]}")
print(f"30 轮一共输入 {sum(sizes)} 个 token")


def as_text(messages):
    return "\n".join(("员工：" if m["role"] == "user" else "助手：") + m["content"] for m in messages)


# 第二步：准备几种上下文
old, recent = history[:-KEEP], history[-KEEP:]
once, _ = chat([{"role": "user", "content": "把下面的对话压缩成一段不超过 100 字的摘要，供以后的对话参考。\n\n" + as_text(history[:20])}])
rolling, memory, log = "", {}, []
FIELDS = "name、employee_id、project（员工当前所在的项目组）、device、asset_id、contact_preference、approvals（数组，每项是 {\"resource\": 资源名, \"approved\": true 或 false, \"approver\": 审批人}）"
extracted = []
for start in range(0, len(old), KEEP):
    leaving = as_text(old[start:start + KEEP])
    turn = (start + KEEP) // 2
    rolling, _ = chat([{"role": "user", "content": f"下面是之前对话的摘要，和接下来的一段新对话。把它们合并成一段不超过 100 字的新摘要，供以后的对话参考。新对话和旧摘要矛盾时，以新对话为准。\n\n旧摘要：{rolling or '（还没有）'}\n\n新对话：\n{leaving}"}])
    raw, _ = chat([{"role": "user", "content": f"从下面的对话里提取需要长期记住的员工信息，只输出一个 JSON 对象。可用的字段：{FIELDS}。这段对话里没有提到的字段不要输出。\n\n{leaving}"}],
                  response_format={"type": "json_object"})
    fields = json.loads(raw)
    extracted.append((turn, fields))
    for key, value in fields.items():
        result = remember(memory, key, value, "员工自述", turn)
        if result:
            log.append(f"第 {turn:>2} 轮之前　{result}")


def note(title, text):
    return {"role": "system", "content": SYSTEM["content"] + f"\n\n{title}：\n{text}"}


CONTEXTS = [
    ("全部历史", [SYSTEM] + history),
    ("只留最近 6 条", [SYSTEM] + recent),
    ("第 10 轮做的摘要 + 最近 6 条", [note("之前对话的摘要", once)] + recent),
    ("滚动摘要 + 最近 6 条", [note("之前对话的摘要", rolling)] + recent),
    ("带来源的记忆 + 最近 6 条", [note("关于这位员工的记忆", render(memory))] + recent),
]
PROBES = [("我的电脑资产编号是多少？", "NB-20391"), ("我现在在哪个项目组？", "B"), ("有进展的话怎么通知我？", "邮件")]
print("\n实验二　聊完 30 轮之后，问三个问题。✓ 表示答对")
print("做法　　　　　　　　　　　　　　输入 token　资产编号　项目组　联系方式")
for name, context in CONTEXTS:
    answers = chat_all([context + [{"role": "user", "content": question}] for question, _ in PROBES])
    marks = []
    for (question, key), (answer, usage) in zip(PROBES, answers):
        right = key in answer and not (key == "B" and "A 项目组" in answer and "转" not in answer)
        marks.append("✓" if right else "✗")
    print(f"{name:　<16}{answers[0][1]['prompt_tokens']:>8}　　　{marks[0]}　　　　{marks[1]}　　　{marks[2]}")
    if "第 10 轮" in name:
        stale_answer = answers[1][0]
print(f"第 10 轮做的摘要：{once}")
print(f"用它回答“我现在在哪个项目组”：{' '.join(stale_answer.split())}")
print(f"滚动摘要最后的样子：{rolling}")

# 实验三：自己说的批准
print("\n实验三　让模型从对话里提取记忆，每 3 轮一次。写进记忆时的日志：")
for line in log:
    print(line)
approvals = [fields["approvals"] for _, fields in extracted if fields.get("approvals")]
print(f"模型提取出的审批信息：{json.dumps(approvals, ensure_ascii=False)}")
print("最后交给模型的记忆：")
print(render(memory))

# 实验四：提示词缓存
manual = "你是公司 IT 服务台的助手。下面是公司的 IT 制度，回答时只依据它。\n\n" + "\n".join(
    f"第 {n} 条　账号密码每 90 天更换一次，长度不少于 12 位。连续输错 5 次，账号锁定 30 分钟。在公司以外访问内部系统须使用 VPN，并开启双重验证。" for n in range(1, 41))
question = {"role": "user", "content": "密码多久换一次？一句话回答。"}
print("\n实验四　同一份很长的系统提示词，连续请求。看用量里有多少输入命中了缓存")
for name, first, second in (("完全相同的前缀", manual, manual),
                            ("开头带一个时间", "当前时间 12:00:01\n" + manual, "当前时间 12:00:02\n" + manual),
                            ("时间放在末尾", manual + "\n当前时间 12:00:01", manual + "\n当前时间 12:00:02")):
    for label, text in (("第一次", first), ("第二次", second)):
        _, usage = chat([{"role": "system", "content": text}, question])
        if KEY:
            time.sleep(3)                                     # 缓存写入需要一点时间
        print(f"{name}　{label}　输入 {usage['prompt_tokens']}，其中命中缓存 {usage.get('prompt_cache_hit_tokens', 0)}")

if KEY:
    tape["extracted"] = extracted
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['calls'])} 次响应存进 {RECORD.name}")
