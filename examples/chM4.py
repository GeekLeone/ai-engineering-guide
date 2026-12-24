"""看图的模型：图片怎么变成 token，读出来的结果怎么用程序核对。
不联网，不调用模型，只用 NumPy。"""
import numpy as np

# 一张采购单上真实的内容。实验里把它画成图片，再让模型读。
RECEIPT = {"items": [
    {"name": "机械键盘", "quantity": 2, "unit_price": 315.00, "amount": 630.00},
    {"name": "显示器支架", "quantity": 1, "unit_price": 268.00, "amount": 268.00},
    {"name": "扩展坞", "quantity": 1, "unit_price": 189.00, "amount": 189.00},
    {"name": "网线", "quantity": 3, "unit_price": 21.00, "amount": 63.00},
    {"name": "鼠标垫", "quantity": 4, "unit_price": 20.00, "amount": 80.00},
], "total": 1230.00}


def number(value):
    try:
        return float(str(value).replace(",", ""))
    except ValueError:
        return None


def check(result):
    """不看图，只看读出来的数自己对不对得上。返回发现的问题。"""
    if not isinstance(result, dict) or not isinstance(result.get("items"), list) or not result["items"]:
        return ["格式不对或没有明细"]
    problems, amounts = [], []
    for row, item in enumerate(result["items"], 1):
        quantity, price, amount = (number(item.get(key)) for key in ("quantity", "unit_price", "amount"))
        if None in (quantity, price, amount):
            problems.append(f"第 {row} 行有读不出的数")
            continue
        amounts.append(amount)
        if abs(quantity * price - amount) > 0.005:
            problems.append(f"第 {row} 行 数量×单价={quantity * price:.2f}，金额写的是 {amount:.2f}")
    total = number(result.get("total"))
    if total is None:
        problems.append("合计读不出")
    elif abs(sum(amounts) - total) > 0.005:
        problems.append(f"明细相加={sum(amounts):.2f}，合计写的是 {total:.2f}")
    return problems


def same(result, truth):
    """读出来的数和真实的单子是不是完全一样（只比数字，不比品名）。"""
    if not isinstance(result, dict) or not isinstance(result.get("items"), list) or len(result["items"]) != len(truth["items"]):
        return False
    rows = all(number(got.get(key)) == want[key] for got, want in zip(result["items"], truth["items"]) for key in ("quantity", "unit_price", "amount"))
    return rows and number(result.get("total")) == truth["total"]


def patches(image, size):
    """把图片切成 size×size 的小块，每块拉平成一个向量。ViT 就是这样把图片变成一串 token 的。"""
    height, width = image.shape[0] // size * size, image.shape[1] // size * size
    grid = image[:height, :width].reshape(height // size, size, width // size, size, -1)
    return grid.transpose(0, 2, 1, 3, 4).reshape(-1, size * size * image.shape[2])


if __name__ == "__main__":
    print("一　图片怎么变成 token（每块 14×14 像素）")
    for width, height in ((1000, 520), (500, 260), (220, 114)):
        tokens = patches(np.zeros((height, width, 3)), 14)
        print(f"{width}×{height} 的图：切成 {len(tokens)} 块，每块是 {tokens.shape[1]} 个数")
    print(f"图上 28 像素高的字，缩到 220 像素宽之后只剩 {28 * 220 / 1000:.0f} 像素高，一个字还不到半块")

    print("\n二　程序核对：不看图，只看数对不对得上")
    print(f"真实的单子：{check(RECEIPT) or '没发现问题'}")
    wrong = {"items": [dict(item) for item in RECEIPT["items"]], "total": 1280.00}
    print(f"合计读成 1,280：{check(wrong)}")
    wrong = {"items": [dict(item) for item in RECEIPT["items"]], "total": 1230.00}
    wrong["items"][2]["amount"] = 139.00
    print(f"第 3 行金额读成 139：{check(wrong)}")

    print("\n三　核对拦不住的错")
    wrong = {"items": [dict(item) for item in RECEIPT["items"]], "total": 1230.00}
    wrong["items"][0].update(quantity=3, unit_price=210.00)
    print(f"第 1 行读成 3 × 210（金额还是 630）：{check(wrong) or '没发现问题'}　和真实的单子一样吗：{same(wrong, RECEIPT)}")
