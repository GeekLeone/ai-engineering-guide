import math
import random


def probabilities(scores, temperature):
    """把一组分数变成一组概率。"""
    if temperature == 0:
        # 温度为 0 没法做除法。约定这时只选分数最高的那一个。
        top = scores.index(max(scores))
        return [1.0 if i == top else 0.0 for i in range(len(scores))]
    # 先减去最高分再取指数，结果不变，但不会因为数字太大而溢出。
    peak = max(scores)
    weights = [math.exp((s - peak) / temperature) for s in scores]
    total = sum(weights)
    return [w / total for w in weights]


# 一个只会说一句话的玩具模型。左边是刚写下的 token，右边是下一个 token 的候选和分数。
# 只有“有”后面出现了两个候选，其余位置都只有一条路。
NEXT = {
    "<开始>": {"你": 0},
    "你": {"有": 0},
    "有": {"5": 3, "10": 2},
    "5": {"天": 0},
    "10": {"天": 0},
    "天": {"年假": 0},
    "年假": {"。": 0},
    "。": {"<结束>": 0},
}


def pick(candidates, probs, rng):
    """按概率抽一个候选。"""
    r = rng.random()
    for candidate, p in zip(candidates, probs):
        r -= p
        if r < 0:
            return candidate
    return candidates[-1]


def generate(temperature, rng):
    """从 <开始> 写到 <结束>，每次只往后接一个 token。"""
    tokens = ["<开始>"]
    while tokens[-1] != "<结束>":
        candidates = NEXT[tokens[-1]]
        probs = probabilities(list(candidates.values()), temperature)
        tokens.append(pick(list(candidates), probs, rng))
    return "".join(tokens[1:-1])


if __name__ == "__main__":
    print("算出来的概率")
    for t in [2, 1, 0.5, 0]:
        five, ten = probabilities([3, 2], t)
        print(f"温度 {t:<3} | 5 天 {five:6.1%} | 10 天 {ten:6.1%}")

    print()
    print("每种温度各生成 1000 次")
    for t in [2, 1, 0.5, 0]:
        rng = random.Random(2026)
        counts = {}
        for _ in range(1000):
            sentence = generate(t, rng)
            counts[sentence] = counts.get(sentence, 0) + 1
        five = counts.get("你有5天年假。", 0)
        ten = counts.get("你有10天年假。", 0)
        print(f"温度 {t:<3} | 你有5天年假。 {five:4} 次 | 你有10天年假。 {ten:4} 次")
