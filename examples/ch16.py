"""读一条调用轨迹：时间花在哪、第一个出错的是哪一步、P95 怎么算、每个成功任务多少钱、日志里的个人信息怎么遮。
不联网，不调用模型。TRACE 和 LATENCIES 是在 deepseek-flash 上实测录下来的。"""
import math
import re

PRICE = {"input": 0.3, "output": 1.2}      # 每一百万 token 的美元价格，第 01 章用过


def tree(spans):
    """把轨迹画出来：每一步的耗时，按最长的那一步的比例画一条横线。"""
    longest = max(span["ms"] for span in spans)
    lines = []
    for span in spans:
        bar = "█" * max(1, round(span["ms"] / longest * 24))
        extra = f"　输入 {span['input']} 输出 {span['output']}" if span["kind"] == "model" else ("" if span["ok"] else "　✗ 失败")
        lines.append(f"{span['ms'] / 1000:>5.2f} 秒 {bar:<24} {'　' if span['kind'] == 'tool' else ''}{span['name']}{extra}")
    return "\n".join(lines)


def first_error(spans):
    """第一个出错的步骤。后面的错多半是它引起的，从它查起。"""
    return next((span for span in spans if not span["ok"]), None)


def percentile(values, p):
    """第 p 百分位：把数从小到大排好，取排在 p% 位置上的那个。P95 就是“100 个里最慢的第 5 个”。"""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * p / 100) - 1)]


def cost(input_tokens, output_tokens):
    return (input_tokens * PRICE["input"] + output_tokens * PRICE["output"]) / 1_000_000


# 顺序有讲究：身份证号里也有一段长得像手机号，所以先遮身份证号。手机号前后不能再挨着数字。
PATTERNS = [(r"(?<!\d)\d{17}[\dXx](?!\d)", "<身份证号>"), (r"(?<!\d)1[3-9]\d{9}(?!\d)", "<手机号>"),
            (r"[\w.+-]+@[\w-]+\.[\w.]+", "<邮箱>"), (r"sk-[A-Za-z0-9_-]{8,}", "<密钥>")]


def redact(text):
    """写日志之前，把手机号、邮箱、身份证号、密钥遮掉。"""
    for pattern, label in PATTERNS:
        text = re.sub(pattern, label, text)
    return text


TRACE = [
    {'name': '模型请求 1', 'kind': 'model', 'ms': 727, 'ok': True, 'input': 432, 'output': 116},
    {'name': 'get_ticket({"ticket_id": "T-1001"})', 'kind': 'tool', 'ms': 350, 'ok': True},
    {'name': 'get_device({"asset_id": "NB-20391"})', 'kind': 'tool', 'ms': 2600, 'ok': True},
    {'name': 'search_policy({"query": "报修 处理时限"})', 'kind': 'tool', 'ms': 800, 'ok': True},
    {'name': '模型请求 2', 'kind': 'model', 'ms': 560, 'ok': True, 'input': 656, 'output': 87},
]
BROKEN = [
    {'name': '模型请求 1', 'kind': 'model', 'ms': 669, 'ok': True, 'input': 432, 'output': 118},
    {'name': 'get_ticket({"ticket_id": "T-1001"})', 'kind': 'tool', 'ms': 350, 'ok': True},
    {'name': 'get_device({"asset_id": "NB-20391"})', 'kind': 'tool', 'ms': 2600, 'ok': False, 'note': '资产系统返回 503，暂时不可用'},
    {'name': 'search_policy({"query": "报修 处理时限"})', 'kind': 'tool', 'ms': 800, 'ok': True},
    {'name': '模型请求 2', 'kind': 'model', 'ms': 751, 'ok': True, 'input': 645, 'output': 117},
]
LATENCIES = {
    1: [374, 528, 564, 483, 462, 598, 481, 486, 392, 531, 481, 557, 482, 706, 665, 532],
    4: [506, 513, 584, 478, 541, 470, 474, 403, 480, 451, 766, 411, 665, 600, 489, 539],
    16: [491, 494, 533, 370, 480, 625, 540, 360, 359, 694, 531, 622, 462, 458, 471, 623],
}

if __name__ == "__main__":
    print("一　一次请求的轨迹")
    print(tree(TRACE))
    model = sum(span["ms"] for span in TRACE if span["kind"] == "model")
    tools = sum(span["ms"] for span in TRACE if span["kind"] == "tool")
    slowest = max(TRACE, key=lambda span: span["ms"])
    print(f"模型 {model / 1000:.1f} 秒，工具 {tools / 1000:.1f} 秒。最慢的一步：{slowest['name']}，占了全程的 {slowest['ms'] / (model + tools):.0%}")

    print("\n二　一条失败的轨迹，找第一个出错的步骤")
    bad = first_error(BROKEN)
    print(f"第 {BROKEN.index(bad) + 1} 步　{bad['name']}　{bad['note']}")
    print(f"它之前的 {BROKEN.index(bad)} 步都正常；出错的是工具，不是模型选错了工具")

    print("\n三　同一批延迟数据，三种说法")
    for level, times in LATENCIES.items():
        print(f"同时 {level:>2} 个请求：平均 {sum(times) / len(times) / 1000:.2f} 秒，中位数 {percentile(times, 50) / 1000:.2f} 秒，P95 {percentile(times, 95) / 1000:.2f} 秒")

    print("\n四　写日志之前遮掉个人信息")
    print(redact("林晓（手机 13812345678，邮箱 linxiao@example.com）报修 NB-20391，密钥 sk-EXAMPLE-NOT-A-REAL-KEY"))
