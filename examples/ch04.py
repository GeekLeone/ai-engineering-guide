import math

def probabilities(scores, temperature):
    if temperature <= 0:
        raise ValueError("这个实验只比较正温度")
    peak = max(scores)
    weights = [math.exp((x - peak) / temperature) for x in scores]
    return [w / sum(weights) for w in weights]

for t in [0.5, 1, 2]:
    a, b = probabilities([3, 2], t)
    print(f"T={t} | 5 天 {a:.1%} | 10 天 {b:.1%}")
