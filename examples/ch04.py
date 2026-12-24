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

# 为了手算，用空格分隔的教学词元，不代表任何厂商的真实分词方式。
parts = {"指令": "只 按 手册 回答", "材料": "满 一年 年假 十天",
         "问题": "两年 有 几天 年假"}
sizes = {k:len(v.split()) for k,v in parts.items()}
window, reserve = 16, 5
print("示意输入", sizes, "剩余", window - sum(sizes.values()) - reserve)
