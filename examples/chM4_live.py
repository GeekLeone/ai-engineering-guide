"""模型知识 M4 的实验：同一张采购单缩成不同的大小，让看图的模型读，再用程序核对。

有密钥：画出采购单（需要 Pillow：pip install pillow），调用模型，把原始响应存进 recM4.json。
没密钥：读 recM4.json，把上次录到的响应原样回放，不需要 Pillow。

    LLM_API_KEY   你的密钥。只放在环境变量里，不要写进代码。
    LLM_BASE_URL  默认 https://api.deepseek.com
    LLM_MODEL     默认 deepseek-flash（要用能看图的模型）
"""
import base64
import io
import json
import os
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from chM4 import RECEIPT, check, same

KEY = os.environ.get("LLM_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
BASE = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "deepseek-flash")
RECORD = Path(__file__).with_name("recM4.json")
WIDTHS = [1000, 300, 160, 120, 100, 80]
ROUNDS = 3
ASK = ('读出这张采购单，只输出 JSON：{"items": [{"name": 品名, "quantity": 数量, "unit_price": 单价, "amount": 金额}], "total": 合计}。'
       "数字照图上写的填，看不清也不要自己算。")

if KEY:
    tape = {"model": MODEL, "base_url": BASE, "runs": {}}
else:
    if not RECORD.exists():
        sys.exit("没有找到 recM4.json。请先设置 LLM_API_KEY 再运行，录一份响应。")
    tape = json.loads(RECORD.read_text(encoding="utf8"))
    print(f"没有密钥，回放 {tape['model']} 的录制响应\n")


def draw(width):
    """画一张 1000 像素宽的采购单，再缩到指定的宽度。返回（PNG 的 data URL，宽，高）。"""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda size: ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", size)
    image = Image.new("RGB", (1000, 520), "white")
    pen = ImageDraw.Draw(image)
    pen.text((40, 30), "办公用品采购单", fill="black", font=font(40))
    pen.text((700, 46), "No. 20261224-017", fill="black", font=font(24))
    for x, head in zip((40, 420, 560, 780), ("品名", "数量", "单价", "金额")):
        pen.text((x, 120), head, fill="black", font=font(28))
    pen.line((40, 165, 960, 165), fill="black", width=2)
    for row, item in enumerate(RECEIPT["items"]):
        y = 185 + row * 52
        for x, value in zip((40, 420, 560, 780), (item["name"], str(item["quantity"]), f"{item['unit_price']:,.2f}", f"{item['amount']:,.2f}")):
            pen.text((x, y), value, fill="black", font=font(28))
    pen.line((40, 450, 960, 450), fill="black", width=2)
    pen.text((560, 462), "合计", fill="black", font=font(30))
    pen.text((780, 462), f"{RECEIPT['total']:,.2f}", fill="black", font=font(30))
    height = round(520 * width / 1000)
    small = image.resize((width, height), Image.LANCZOS)
    buffer = io.BytesIO()
    small.save(buffer, "PNG")
    Path(__file__).with_name("m4").mkdir(exist_ok=True)
    small.save(Path(__file__).with_name("m4") / f"receipt-{width}.png")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode(), width, height


def look(name, model, image_url, ask=ASK, as_json=True):
    if not KEY:
        return tape["runs"][name]
    content = [{"type": "text", "text": ask}, {"type": "image_url", "image_url": {"url": image_url}}]
    body = {"model": model, "messages": [{"role": "user", "content": content}], "max_tokens": 600}
    if as_json:
        body["response_format"] = {"type": "json_object"}
    if "deepseek" in BASE:
        body["thinking"] = {"type": "disabled"}
    request = urllib.request.Request(BASE + "/chat/completions", data=json.dumps(body).encode("utf8"),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            reply = json.load(response)
    except urllib.error.HTTPError as error:
        sys.exit(f"接口返回 {error.code}：{error.read().decode('utf8', 'replace')[:300]}")
    tape["runs"][name] = reply
    return reply


def parse(reply):
    try:
        return json.loads(reply["choices"][0]["message"]["content"])
    except (ValueError, TypeError):
        return None


images = {width: draw(width) for width in WIDTHS} if KEY else {width: (None, width, round(520 * width / 1000)) for width in WIDTHS}
jobs = [(width, round_number) for width in WIDTHS for round_number in range(ROUNDS)]
with ThreadPoolExecutor(5 if KEY else 1) as pool:
    replies = list(pool.map(lambda job: look(f"size/{job[0]}/{job[1]}", MODEL, images[job[0]][0]), jobs))

print(f"实验一　同一张采购单缩成 {len(WIDTHS)} 种大小，每种读 {ROUNDS} 遍")
caught = slipped = 0
samples = {}
for width in WIDTHS:
    mine = [(parse(reply), reply) for job, reply in zip(jobs, replies) if job[0] == width]
    right = sum(same(result, RECEIPT) for result, _ in mine)
    flagged = sum(bool(check(result)) for result, _ in mine if not same(result, RECEIPT))
    caught, slipped = caught + flagged, slipped + (len(mine) - right - flagged)
    tokens = mine[0][1]["usage"]["prompt_tokens"]
    for result, _ in mine:
        if not same(result, RECEIPT) and width not in samples:
            samples[width] = result
    print(f"{width}×{images[width][2]} 像素：输入 {tokens} 个 token，全对 {right} / {len(mine)}，读错的里面被程序核对拦下 {flagged} 次")
print(f"读错的一共 {caught + slipped} 次：程序核对拦下 {caught} 次，漏过 {slipped} 次")

print("\n实验二　读错的时候它读成了什么")
for width, result in samples.items():
    total = result.get("total") if isinstance(result, dict) else None
    print(f"{width} 像素宽：合计读成 {total}；核对结果：{'；'.join(check(result)) or '没发现问题'}")

print("\n实验三　把同一张图发给一个不会看图的模型")
reply = look("blind", "deepseek-v4-pro", images[1000][0])
result = parse(reply)
print(f"让它读成 JSON：没有报错，输入只有 {reply['usage']['prompt_tokens']} 个 token（能看图的模型是 {replies[0]['usage']['prompt_tokens']} 个），返回 {reply['choices'][0]['message']['content']}")
for n in range(3):
    reply = look(f"blind/ask/{n}", "deepseek-v4-pro", images[1000][0], ask="图里的合计金额是多少？只回答数字。", as_json=False)
    print(f"直接问合计，第 {n + 1} 遍：{' '.join((reply['choices'][0]['message']['content'] or '').split())[:60]}")

if KEY:
    RECORD.write_text(json.dumps(tape, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(f"\n已把 {len(tape['runs'])} 次响应存进 {RECORD.name}")
