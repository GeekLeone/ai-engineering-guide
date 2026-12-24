"""模型知识 M3 的实验：思考模式开和关、输出长度和输入长度各自对耗时的影响、提示词缓存。

有密钥：调用模型，并把原始响应和耗时存进 recM3.json。
没密钥：读 recM3.json，把上次录到的响应和耗时原样回放。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
    LLM_MODEL     默认 deepseek-flash
思考模式的开关用的是 DeepSeek 的 thinking 参数，换别家要改成对应的写法。
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("recM3.json")
PRICE = {"hit": 0.006, "miss": 0.3, "output": 1.2}   # deepseek-flash 高峰时段，美元 / 百万 token

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 recM3.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


def chat(name, messages, thinking=False, max_tokens=4000):
    """返回（回答，用量，秒数）。"""
    if not KEY:
        item = tape["runs"][name]
    else:
        body = {"model": MODEL, "messages": messages, "max_tokens": max_tokens, "thinking": {"type": "enabled" if thinking else "disabled"}}
        request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                         headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
        started = time.perf_counter()
        try:
            with urllib.request.urlopen(request, timeout=300) as response:
                reply = json.load(response)
        except urllib.error.HTTPError as error:
            sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
        item = tape["runs"][name] = {"reply": reply, "seconds": round(time.perf_counter() - started, 2)}
    return (item["reply"]["choices"][0]["message"].get("content") or "").strip(), item["reply"]["usage"], item["seconds"]


QUESTIONS = [
    ("一个会议室，周一到周五每天上午可订 3 个时段、下午可订 4 个时段。甲组每周要订 9 个时段，且任意一天不能超过 2 个；乙组每周要订 12 个时段，且每天上午至多 1 个。两个组不能订同一个时段。一周里最多还能剩下多少个空闲时段？", 14),
    ("一批工单，第一天处理了总数的三分之一多 4 张，第二天处理了剩下的一半少 2 张，还剩 20 张。这批工单一共多少张？", 60),
    ("服务器甲每 6 小时备份一次，乙每 8 小时一次，丙每 15 小时一次。周一 0 点三台同时备份。下一次三台同时备份是在多少小时之后？", 120),
    ("一个四位数的密码，各位数字互不相同，千位是 3，末位是 0 或 5。这样的密码有多少个？", 112),
    ("12 个人分成三个班，每班 4 人，三个班不区分名字，只看谁和谁同班。甲和乙必须同班。一共有多少种分法？", 1575),
]
ROUNDS = 3


def number(text):
    found = re.findall(r"\d+", text.replace(",", ""))
    return int(found[-1]) if found else None


print(f"实验一　思考模式关和开（{len(QUESTIONS)} 道要算几步的题，每道 {ROUNDS} 遍）")
jobs = [(mode, q, r) for mode in (False, True) for q in range(len(QUESTIONS)) for r in range(ROUNDS)]
with ThreadPoolExecutor(6 if KEY else 1) as pool:
    results = list(pool.map(lambda job: chat(f"think/{int(job[0])}/{job[1]}/{job[2]}", [{"role": "user", "content": QUESTIONS[job[1]][0] + "只回答一个数字。"}], thinking=job[0]), jobs))
for mode in (False, True):
    mine = [(job, result) for job, result in zip(jobs, results) if job[0] == mode]
    right = sum(number(answer) == QUESTIONS[job[1]][1] for job, (answer, _, _) in mine)
    output = sum(usage["completion_tokens"] for _, (_, usage, _) in mine) / len(mine)
    seconds = sorted(s for _, (_, _, s) in mine)[len(mine) // 2]
    per_question = " ".join(str(sum(number(a) == QUESTIONS[job[1]][1] for job, (a, _, _) in mine if job[1] == q)) for q in range(len(QUESTIONS)))
    print(f"{'开' if mode else '关'}：答对 {right} / {len(mine)}（各题答对的遍数 {per_question}），平均输出 {output:.0f} 个 token，耗时中位数 {seconds:.1f} 秒")

print("\n实验二　耗时跟着谁走")
FILL = "下面是公司的一条制度，仅供参考：员工应当妥善保管自己的账号和密码，不得转借他人。" * 100
for label, words in (("输出短", 30), ("输出中", 300), ("输出长", 1200)):
    _, usage, seconds = chat(f"length/out/{words}", [{"role": "user", "content": f"用大约 {words} 个字介绍一下怎样设置一个安全的密码。"}])
    print(f"{label}：输入 {usage['prompt_tokens']}，输出 {usage['completion_tokens']} 个 token，{seconds:.1f} 秒")
for label, text in (("输入短", ""), ("输入长", FILL)):
    _, usage, seconds = chat(f"length/in/{len(text)}", [{"role": "user", "content": text + "用一句话说：密码应该多久换一次？"}])
    print(f"{label}：输入 {usage['prompt_tokens']}，输出 {usage['completion_tokens']} 个 token，{seconds:.1f} 秒")

print("\n实验三　提示词缓存（同一段长前缀，连着问 4 个不同的问题）")
PREFIX = "你是公司 IT 服务台的助手。下面是制度全文。\n" + "".join(f"第 {n} 条　员工申请第 {n} 类资料库权限时，须由对应负责人审批，审批时限为 {n % 5 + 1} 个工作日。\n" for n in range(1, 161))
total_without = total_with = 0
for n, question in enumerate(["第 7 条的审批时限是几天？", "第 23 条的审批时限是几天？", "第 88 条的审批时限是几天？", "第 150 条的审批时限是几天？"]):
    _, usage, seconds = chat(f"cache/{n}", [{"role": "system", "content": PREFIX}, {"role": "user", "content": question + "只回答数字。"}])
    hit, miss = usage.get("prompt_cache_hit_tokens", 0), usage.get("prompt_cache_miss_tokens", usage["prompt_tokens"])
    with_cache = (hit * PRICE["hit"] + miss * PRICE["miss"] + usage["completion_tokens"] * PRICE["output"]) / 1e6
    without = ((hit + miss) * PRICE["miss"] + usage["completion_tokens"] * PRICE["output"]) / 1e6
    total_with, total_without = total_with + with_cache, total_without + without
    print(f"第 {n + 1} 次：输入 {hit + miss}，命中缓存 {hit}，{seconds:.1f} 秒，费用 {with_cache * 100:.4f} 美分")
    if KEY:
        time.sleep(2)
print(f"4 次合计：{total_with * 100:.4f} 美分；如果没有缓存：{total_without * 100:.4f} 美分")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['runs'])} 次响应存进 {RECORD.name}")
