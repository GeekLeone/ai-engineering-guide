"""第 01 章的实验：第一次调用模型。

有密钥：调用模型，并把原始响应存进 rec01.json。
没密钥：读 rec01.json，把上次录到的响应原样回放。
想自己和助手聊：python ch01_live.py chat（需要密钥）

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
from pathlib import Path

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("rec01.json")
CHAT = sys.argv[1:] == ["chat"]

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "calls": []}
elif CHAT:
    sys.exit("聊天模式要调用真实模型，请先设置 LLM_API_KEY。")
else:
    if not RECORD.exists():
        sys.exit("没有找到 rec01.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")
position = 0


def post(body, key=None):
    request = urllib.request.Request(
        BASE + "/chat/completions",
        data=json.dumps(body).encode("utf8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + (key or KEY)},
    )
    return urllib.request.urlopen(request, timeout=120)


def build(messages, **options):
    body = {"model": MODEL, "messages": messages, "temperature": 0, "max_tokens": 300, **options}
    if "deepseek" in BASE:
        body["thinking"] = {"type": "disabled"}   # 关掉思考模式，回答快得多
    return body


def replay():
    global position
    position += 1
    return tape["calls"][position - 1]


def chat(messages, key=None, **options):
    """发一次请求，返回整份响应。出错时返回 {"error": 状态码, "body": 接口给的说明}。"""
    if not KEY:
        return replay()
    try:
        with post(build(messages, **options), key) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        reply = {"error": error.code, "body": error.read().decode("utf8", "replace")[:300]}
    tape["calls"].append(reply)
    return reply


def stream(messages):
    """流式请求。返回一个列表，每项是（收到的时刻，这一小段文字）。"""
    if not KEY:
        return replay()["chunks"]
    start, chunks = time.time(), []
    with post(build(messages, stream=True)) as response:
        for line in response:                      # 服务器每写出一小段，就发来一行 data: {...}
            line = line.decode("utf8").strip()
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            piece = json.loads(line[5:])["choices"][0]["delta"].get("content")
            if piece:
                chunks.append([round(time.time() - start, 2), piece])
    tape["calls"].append({"chunks": chunks})
    return chunks


def text(reply):
    return " ".join(reply["choices"][0]["message"]["content"].split())


SYSTEM = "你是公司 IT 服务台的助手，只回答和账号、权限、办公设备、网络有关的问题，别的问题礼貌地说明帮不上。回答不超过三句话。"

if CHAT:
    # 命令行版的服务台问答。历史由这段程序自己保存，每一轮都把全部历史发过去。
    history = [{"role": "system", "content": SYSTEM}]
    print("和服务台助手聊天。直接回车退出。")
    while True:
        said = input("你：").strip()
        if not said:
            sys.exit()
        history.append({"role": "user", "content": said})
        reply = chat(history)
        if "error" in reply:
            sys.exit(f"接口返回 {reply['error']}：{reply['body']}")
        history.append({"role": "assistant", "content": reply["choices"][0]["message"]["content"]})
        print("助手：" + text(reply))
        print(f"    （这一轮输入 {reply['usage']['prompt_tokens']} token，输出 {reply['usage']['completion_tokens']} token）")

# 实验一：两次请求各发各的
first = [{"role": "user", "content": "我叫林然，在市场部，工号 1024。"}]
second = [{"role": "user", "content": "我的工号是多少？"}]
print("实验一　两次请求，各发各的")
print("请求 1　用户：" + first[0]["content"])
answer = chat(first)
print("        模型：" + text(answer))
print("请求 2　用户：" + second[0]["content"])
print("        模型：" + text(chat(second)))

# 实验二：第二次请求把前面的对话一起发过去
print("\n实验二　第二次请求带上前面的对话")
carried = first + [{"role": "assistant", "content": answer["choices"][0]["message"]["content"]}] + second
for message in carried:
    print(f"    发送 {message['role']}：" + " ".join(message["content"].split()))
print("        模型：" + text(chat(carried)))

# 实验三：同一个问题，有没有系统提示词
question = [{"role": "user", "content": "帮我写一首关于春天的四句诗"}]
print("\n实验三　同一个问题，有没有系统提示词")
print("没有系统提示词：" + text(chat(question)))
print("有系统提示词　：" + text(chat([{"role": "system", "content": SYSTEM}] + question)))

# 实验四：聊六轮，每轮看用量
TURNS = [
    "我叫林然，在市场部，工号 1024。我的电脑连不上公司 Wi-Fi。",
    "重启过了，还是不行。",
    "用手机热点可以上网。",
    "那我该找谁处理？",
    "连接的时候提示“无法获取 IP 地址”。",
    "好，我先按你说的试试。",
]
print("\n实验四　聊六轮，每轮的用量")
history = [{"role": "system", "content": SYSTEM}]
total_in = total_out = 0
for number, said in enumerate(TURNS, 1):
    history.append({"role": "user", "content": said})
    reply = chat(history)
    history.append({"role": "assistant", "content": reply["choices"][0]["message"]["content"]})
    usage = reply["usage"]
    total_in += usage["prompt_tokens"]
    total_out += usage["completion_tokens"]
    print(f"第 {number} 轮　发送 {len(history) - 1} 条消息　输入 {usage['prompt_tokens']:>3} token　输出 {usage['completion_tokens']:>3} token")
    print(f"    用户：{said}\n    助手：{text(reply)}")
print(f"六轮合计　输入 {total_in} token　输出 {total_out} token")
print("最后一轮的 usage 原文：" + json.dumps(reply["usage"], ensure_ascii=False))

# 实验五：只保留最近两轮，再问工号
print("\n实验五　只保留最近两轮对话，问名字和部门")
ask = {"role": "user", "content": "我叫什么名字？在哪个部门？"}
short = [history[0]] + history[-4:] + [ask]
full = history + [ask]
for name, messages in (("全部历史", full), ("最近两轮", short)):
    reply = chat(messages)
    print(f"{name}　发送 {len(messages)} 条消息　输入 {reply['usage']['prompt_tokens']} token　模型：{text(reply)}")

# 实验六：流式输出
print("\n实验六　流式输出")
chunks = stream([{"role": "system", "content": SYSTEM},
                 {"role": "user", "content": "电脑连不上公司 Wi-Fi，我自己可以先检查哪几样？"}])
print(f"一共收到 {len(chunks)} 段，第一段在 {chunks[0][0]} 秒到达，最后一段在 {chunks[-1][0]} 秒到达")
print("前 8 段：" + " | ".join(piece for _, piece in chunks[:8]))
print("拼起来：" + " ".join("".join(piece for _, piece in chunks).split()))

# 实验七：两种出错的请求
print("\n实验七　出错的请求")
bad_key = chat(second, key="sk-this-key-is-wrong")
print(f"密钥写错　　状态码 {bad_key['error']}　{bad_key['body']}")
bad_value = chat(second, temperature=9)
print(f"温度写成 9　状态码 {bad_value['error']}　{bad_value['body']}")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['calls'])} 次响应存进 {RECORD.name}")
