"""用 NumPy 手写一层自注意力：看权重、换一个词、去掉 √d_k、去掉位置、加上因果掩码，最后数一数参数。
不联网，不调用模型。前面几个实验里的词向量和权重矩阵是手工设的，为了能看懂每个数；真模型里它们是训练出来的。"""
import numpy as np

FEATURES = ["动物", "物品", "动作", "代词", "状态", "标点"]
WORDS = {"小猫": [1, 0, 0, 0, 0, 0], "老鼠": [1, 0, 0, 0, 0, 0], "皮球": [0, 1, 0, 0, 0, 0], "追": [0, 0, 1, 0, 0, 0],
         "它": [0, 0, 0, 1, 0, 0], "饿": [0, 0, 0, 0, 1, 0], "了": [0, 0, 0, 0, 1, 0], "，": [0, 0, 0, 0, 0, 1]}


def embed(tokens):
    return np.array([WORDS[token] for token in tokens], dtype=float)


def softmax(x):
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def attention(X, WQ, WK, WV, mask=None, scale=True):
    """一层自注意力。X 每行是一个词的向量。返回（注意力权重，每个词的新向量）。"""
    Q, K, V = X @ WQ, X @ WK, X @ WV              # 每个词各出一份“我要找什么”“我是什么”“我能给什么”
    scores = Q @ K.T                              # 每个词的 Q 和所有词的 K 做内积，得到一张打分表
    if scale:
        scores = scores / np.sqrt(K.shape[-1])    # 除以 √d_k
    if mask is not None:
        scores = np.where(mask, scores, -1e9)     # 不许看的位置打成极小的分
    weights = softmax(scores)                     # 每一行变成加起来等于 1 的权重
    return weights, weights @ V                   # 新向量 = 按权重把大家的 V 加起来


def pick(rows):
    """手工设一个矩阵：rows 里写“第几个特征，放大几倍”，每一项占一列。"""
    matrix = np.zeros((len(FEATURES), len(rows)))
    for column, (feature, value) in enumerate(rows):
        matrix[FEATURES.index(feature), column] = value
    return matrix


# 第一个头：代词去找动物。Q 只在“代词”上有值，K 只在“动物”上有值，两边对上了分数才高。
HEAD1 = {"WQ": pick([("代词", 4), ("代词", 0)]), "WK": pick([("动物", 1), ("动物", 0)])}
# 第二个头：动物去找动作。
HEAD2 = {"WQ": pick([("动物", 4), ("动物", 0)]), "WK": pick([("动作", 1), ("动作", 0)])}
WV = np.eye(len(FEATURES))


def show(tokens, row, weights):
    return f"“{tokens[row]}”看别的词的权重：" + "　".join(f"{token} {weight:.2f}" for token, weight in zip(tokens, weights[row]))


def position(length, d):
    """正弦位置编码：每个位置一个固定的向量。"""
    at = np.arange(length)[:, None] / 10000 ** (np.arange(0, d, 2) / d)
    return np.stack([np.sin(at), np.cos(at)], axis=-1).reshape(length, d)


def layer_parameters(d, ffn=4):
    """一层 Transformer 的参数量：注意力部分的 Q、K、V、输出四个矩阵，前馈部分的两个矩阵，各带偏置，加两个归一化层。"""
    attention_part = 4 * (d * d + d)
    feed_forward = (d * ffn * d + ffn * d) + (ffn * d * d + d)
    return attention_part, feed_forward, 2 * 2 * d


if __name__ == "__main__":
    tokens = ["小猫", "追", "老鼠", "，", "它", "饿", "了"]
    X = embed(tokens)
    print("一　一层自注意力")
    weights, _ = attention(X, HEAD1["WQ"], HEAD1["WK"], WV)
    print(show(tokens, 4, weights))
    print(show(tokens, 1, weights))

    print("\n二　把“老鼠”换成“皮球”")
    changed = ["小猫", "追", "皮球", "，", "它", "饿", "了"]
    weights, _ = attention(embed(changed), HEAD1["WQ"], HEAD1["WK"], WV)
    print(show(changed, 4, weights))

    print("\n三　两个头看的东西不一样")
    for name, head in (("第一个头", HEAD1), ("第二个头", HEAD2)):
        weights, _ = attention(X, head["WQ"], head["WK"], WV)
        print(f"{name}　{show(tokens, 0, weights)}")

    print("\n四　不除以 √d_k 会怎样（8 个随机的词，看最大的那个权重，20 次取平均）")
    for d in (4, 64, 1024):
        noise, raw, scaled = np.random.RandomState(d), [], []
        for _ in range(20):
            query, keys = noise.randn(d), noise.randn(8, d)
            raw.append(softmax(keys @ query).max())
            scaled.append(softmax(keys @ query / np.sqrt(d)).max())
        print(f"向量 {d} 维：不除，最大权重平均 {np.mean(raw):.2f}；除以 √{d}，平均 {np.mean(scaled):.2f}")

    print("\n五　不告诉它位置")
    noise = np.random.RandomState(0)
    WQ, WK, WV2 = noise.randn(6, 6), noise.randn(6, 6), noise.randn(6, 6)
    first, second = ["小猫", "追", "皮球"], ["皮球", "追", "小猫"]
    plain = [attention(embed(s), WQ, WK, WV2)[1][1] for s in (first, second)]
    placed = [attention(embed(s) + position(3, 6), WQ, WK, WV2)[1][1] for s in (first, second)]
    print(f"“小猫追皮球”和“皮球追小猫”里，“追”得到的新向量一样吗？不加位置：{np.allclose(*plain)}；加上位置：{np.allclose(*placed)}")

    print("\n六　只许看前面（因果掩码）")
    mask = np.tril(np.ones((len(tokens), len(tokens)), dtype=bool))
    weights, _ = attention(X, HEAD1["WQ"], HEAD1["WK"], WV, mask=mask)
    print(show(tokens, 4, weights))
    print(show(tokens, 0, weights))

    print("\n七　参数在哪（GPT-2 small：768 维，12 层，词表 50257，最长 1024 个位置）")
    attention_part, feed_forward, norms = layer_parameters(768)
    per_layer = attention_part + feed_forward + norms
    total = 12 * per_layer + 50257 * 768 + 1024 * 768 + 2 * 768
    print(f"一层：注意力 {attention_part / 1e6:.2f} 百万，前馈 {feed_forward / 1e6:.2f} 百万，前馈占 {feed_forward / per_layer:.0%}")
    print(f"12 层加上词向量和位置向量：{total / 1e6:.1f} 百万")
