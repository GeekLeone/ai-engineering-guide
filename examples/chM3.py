"""推理这一侧的几笔账：KV Cache 省了多少计算、模型和缓存占多少显存、量化丢了多少精度、缓存和思考模式各花多少钱。
不联网，不调用模型，只用 NumPy。THINKING 和 CACHE_CALLS 是在 deepseek-flash 上实测录下来的用量。"""
import numpy as np

PRICE = {"hit": 0.006, "miss": 0.3, "output": 1.2}   # deepseek-flash 高峰时段，美元 / 百万 token


def passes(prompt, generate, cache):
    """生成 generate 个 token，一共要让多少个 token 过一遍模型。
    没有缓存：每生成一个，都把前面所有的重新算一遍。有缓存：提示词算一次，之后每步只算新的那一个。"""
    if cache:
        return prompt + generate
    return sum(prompt + step for step in range(generate))


def softmax(x):
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def last_token(X, WQ, WK, WV, cached=None):
    """算最后一个词的注意力输出。cached 是前面那些词已经算好的 K 和 V；给了就只算新词的。"""
    if cached is None:
        K, V = X @ WK, X @ WV                                        # 全部重算
    else:
        K, V = np.vstack([cached[0], X[-1:] @ WK]), np.vstack([cached[1], X[-1:] @ WV])   # 只算最后一个
    weights = softmax(X[-1] @ WQ @ K.T / np.sqrt(K.shape[-1]))
    return weights @ V, (K, V)


def weights_gb(parameters_billion, bits):
    """模型参数占多少 GB：参数个数 × 每个参数几位 ÷ 8。"""
    return parameters_billion * 1e9 * bits / 8 / 1e9


def kv_cache_gb(layers, kv_heads, head_dim, tokens, bits=16):
    """KV Cache 占多少 GB：每层、每个 KV 头、每个 token，都要存一份 K 和一份 V。"""
    return 2 * layers * kv_heads * head_dim * tokens * bits / 8 / 1e9


def quantize(W, bits):
    """最简单的量化：把每个数就近放进 2^bits 个等间隔的格子里。"""
    levels = 2 ** (bits - 1) - 1
    step = np.abs(W).max() / levels
    return np.round(W / step) * step


# 实测用量。THINKING：思考模式关 / 开，各 15 次（5 道题 × 3 遍）的（答对几次，输入 token 合计，输出 token 合计）。
THINKING = {"关": (6, 852, 197), "开": (15, 1242, 2986)}
# CACHE_CALLS：同一段长前缀连问 4 次，每次的（命中缓存的输入，没命中的输入，输出）。
CACHE_CALLS = [(0, 5311, 1), (5120, 191, 1), (5120, 191, 1), (5120, 191, 1)]

if __name__ == "__main__":
    print("一　KV Cache 省了多少（提示词 1000 个 token，生成 200 个）")
    without, with_cache = passes(1000, 200, cache=False), passes(1000, 200, cache=True)
    print(f"没有缓存：{without} 个 token 过模型；有缓存：{with_cache} 个；差 {without / with_cache:.0f} 倍")
    noise = np.random.RandomState(0)
    X, WQ, WK, WV = noise.randn(6, 8), noise.randn(8, 8), noise.randn(8, 8), noise.randn(8, 8)
    _, cached = last_token(X[:5], WQ, WK, WV)
    full, _ = last_token(X, WQ, WK, WV)
    fast, _ = last_token(X, WQ, WK, WV, cached)
    print(f"第 6 个词：全部重算和用缓存只算新词，结果一样吗？{np.allclose(full, fast)}")

    print("\n二　一个 80 亿参数的模型要多少显存")
    for name, bits in (("32 位浮点", 32), ("16 位浮点", 16), ("8 位整数", 8), ("4 位整数", 4)):
        print(f"{name}：参数 {weights_gb(8, bits):.0f} GB")
    full_heads, grouped = kv_cache_gb(32, 32, 128, 8192), kv_cache_gb(32, 8, 128, 8192)
    print(f"KV Cache（32 层，8192 个 token，每个请求一份）：每个头各存一份 {full_heads:.1f} GB；GQA 四个头共用一份 {grouped:.1f} GB")
    print(f"24 GB 的显卡，4 位量化加 GQA：参数 {weights_gb(8, 4):.0f} GB，剩下的大约够同时放 {int((24 - weights_gb(8, 4) - 2) / grouped)} 个 8192 token 的请求（留 2 GB 余量）")

    print("\n三　量化丢了多少精度（一个 256×256 的矩阵，算 W·x 的相对误差）")
    W, x = noise.randn(256, 256) / 16, noise.randn(256)
    for bits in (8, 4, 2):
        error = np.linalg.norm(quantize(W, bits) @ x - W @ x) / np.linalg.norm(W @ x)
        print(f"{bits} 位：{error:.1%}")

    print("\n四　提示词缓存省了多少钱（实测用量）")
    cost = lambda hit, miss, output: (hit * PRICE["hit"] + miss * PRICE["miss"] + output * PRICE["output"]) / 1e6
    with_cache = sum(cost(*call) for call in CACHE_CALLS)
    without = sum(cost(0, hit + miss, output) for hit, miss, output in CACHE_CALLS)
    print(f"4 次请求：有缓存 {with_cache * 100:.4f} 美分，没有缓存 {without * 100:.4f} 美分，省了 {1 - with_cache / without:.0%}")

    print("\n五　思考模式值不值（实测用量）")
    for mode in ("关", "开"):
        right, input_tokens, output_tokens = THINKING[mode]
        total = cost(0, input_tokens, output_tokens)
        print(f"{mode}：答对 {right} / 15，输出 {output_tokens} 个 token，共 {total * 100:.4f} 美分，每答对一题 {total * 100 / right:.4f} 美分")
