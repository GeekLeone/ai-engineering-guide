"""训练在做什么，以及 LoRA：在一个小矩阵上比较全量微调和低秩微调。
不联网，不调用模型，只用 NumPy。矩阵只有 64×64，是为了几秒钟跑完；道理和大模型上是一样的。"""
import numpy as np

CORPUS = ["密码每九十天更换一次", "密码输错五次会锁定", "申请权限找负责人审批", "申请报修先查保修期", "权限分只读和写两级"]


def softmax(x):
    e = np.exp(x - x.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)


def train_next_char(corpus, steps=300, rate=1.0):
    """最小的“语言模型”：一张表，记着每个字后面接各个字的分数。训练就是反复调这张表，让真正的下一个字概率变高。"""
    chars = sorted(set("".join(corpus)))
    index = {c: i for i, c in enumerate(chars)}
    pairs = [(index[a], index[b]) for line in corpus for a, b in zip(line, line[1:])]
    before, after = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
    table = np.zeros((len(chars), len(chars)))
    losses = []
    for _ in range(steps):
        probability = softmax(table[before])                              # 每个位置上，模型认为下一个字是什么
        losses.append(-np.log(probability[np.arange(len(pairs)), after]).mean())  # 交叉熵：正确的字概率越低，损失越大
        gradient = probability
        gradient[np.arange(len(pairs)), after] -= 1                       # 对分数的梯度 = 预测的概率 − 正确答案
        np.add.at(table, before, -rate * gradient / len(pairs))           # 往让损失变小的方向挪一点
    return chars, index, table, losses


D, N = 64, 512


def make_task(rank, seed=0):
    """造一个微调任务：预训练好的矩阵 W0，和新任务真正需要的矩阵 W0 + 变化量。rank 是变化量的秩。"""
    noise = np.random.RandomState(seed)
    W0 = noise.randn(D, D) / np.sqrt(D)
    change = noise.randn(D, rank) @ noise.randn(rank, D)
    change /= np.linalg.norm(change, 2)                       # 缩放一下，让变化量不大不小
    X = noise.randn(N, D)
    return W0, X, X @ (W0 + change)


def loss(W, X, Y):
    return float(((X @ W - Y) ** 2).mean())


def full_finetune(W0, X, Y, steps=400, rate=0.3):
    """全量微调：W0 的每一个数都可以改。"""
    W = W0.copy()
    for _ in range(steps):
        W -= rate * X.T @ (X @ W - Y) / len(X)
    return W, W.size


def lora(W0, X, Y, r, alpha=None, steps=400, rate=0.3, seed=1):
    """LoRA：W0 冻住不动，只训练两个小矩阵 B（D×r）和 A（r×D），用 W0 + (alpha/r)·B·A 代替 W0。"""
    alpha = alpha or r
    A = np.random.RandomState(seed).randn(r, D) / np.sqrt(D)   # A 随机
    B = np.zeros((D, r))                                       # B 全零，所以一开始 B·A = 0，模型和微调前一模一样
    scale = alpha / r
    with np.errstate(all="ignore"):
        for _ in range(steps):
            G = X.T @ (X @ (W0 + scale * B @ A) - Y) / len(X)  # 损失对整个矩阵的梯度
            B, A = B - rate * scale * G @ A.T, A - rate * scale * B.T @ G
    if not np.isfinite(A).all() or np.abs(A).max() > 1e6:
        return None, A.size + B.size                           # 步子太大，数值炸了
    return W0 + scale * B @ A, A.size + B.size                 # 训练完把 B·A 加回 W0，推理时没有任何额外开销


if __name__ == "__main__":
    print("一　训练在做什么")
    chars, index, table, losses = train_next_char(CORPUS)
    guess = lambda c: "、".join(f"{chars[i]} {p:.2f}" for i, p in enumerate(softmax(table[index[c]])) if p > 0.1)
    print(f"{len(chars)} 个字，训练前损失 {losses[0]:.2f}（等于瞎猜：ln {len(chars)} = {np.log(len(chars)):.2f}），训练 300 步后 {losses[-1]:.2f}")
    print(f"“密”后面接：{guess('密')}　“码”后面接：{guess('码')}　“请”后面接：{guess('请')}")

    print("\n二　全量微调和 LoRA（新任务需要的变化量，秩是 2）")
    W0, X, Y = make_task(rank=2)
    print(f"微调前损失 {loss(W0, X, Y):.4f}")
    W, count = full_finetune(W0, X, Y)
    print(f"全量微调：训练 {count} 个参数，损失 {loss(W, X, Y):.4f}")
    for r in (1, 2, 4, 8):
        W, count = lora(W0, X, Y, r)
        print(f"LoRA r={r}：训练 {count} 个参数（全量的 {count / W0.size:.0%}），损失 {loss(W, X, Y):.4f}")

    print("\n三　变化量本身不是低秩的时候（秩 32）")
    W0, X, Y = make_task(rank=32)
    print(f"微调前损失 {loss(W0, X, Y):.4f}　全量微调 {loss(full_finetune(W0, X, Y)[0], X, Y):.4f}")
    print("　".join(f"LoRA r={r}：{loss(lora(W0, X, Y, r)[0], X, Y):.4f}" for r in (2, 8, 32)))

    print("\n四　alpha 在调什么（r=8，学习率不变）")
    W0, X, Y = make_task(rank=2)
    for alpha in (2, 8, 16, 64):
        W, _ = lora(W0, X, Y, 8, alpha=alpha, steps=20)
        print(f"alpha={alpha}（放大 {alpha / 8:g} 倍）：20 步后损失 " + (f"{loss(W, X, Y):.4f}" if W is not None else "发散了"))

    print("\n五　放到真实的尺寸上")
    d, layers, r = 4096, 32, 8
    trainable = layers * 2 * (d * r + r * d)
    print(f"4096 维、32 层的模型，给每层注意力的两个矩阵加 r=8 的 LoRA：训练 {trainable / 1e6:.1f} 百万个参数")
    print(f"这两个矩阵本身有 {layers * 2 * d * d / 1e6:.0f} 百万个参数，LoRA 是它的 {trainable / (layers * 2 * d * d):.2%}")
