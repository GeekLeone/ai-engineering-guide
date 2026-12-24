"""在二维的点上训练一个极小的扩散模型，看起始噪声、采样步数和引导强度各自怎么影响结果。
不联网，不调用模型，只用 NumPy，几秒钟跑完。真的文生图模型处理的是图片压缩后的几万个数，这里把“一张图”简化成平面上的一个点。"""
import numpy as np

T = 100                                             # 加噪一共分 100 步
BETAS = np.linspace(1e-4, 0.08, T)
KEEP = np.cumprod(1 - BETAS)                        # 第 t 步时，原来的数据还剩多少（从接近 1 降到接近 0）
LABELS = ["无", "点", "环"]                         # 两种“图”：中间一个点，外面一个环。“无”表示不给提示词
RADIUS = 2.0                                        # 环的半径
LIMIT = 4.0                                         # 数据的取值范围：横竖坐标都在 ±4 以内


def make_data(count, noise):
    """训练数据：一半是“点”，挤在原点附近；一半是“环”，落在半径 2 的圆上。各带着自己的标签。"""
    labels = noise.randint(1, 3, count)
    angle = noise.uniform(0, 2 * np.pi, count)
    radius = np.where(labels == 2, RADIUS + 0.1 * noise.randn(count), 0.2 * np.abs(noise.randn(count)))
    return np.column_stack([radius * np.cos(angle), radius * np.sin(angle)]), labels


def add_noise(points, t, noise):
    """加噪：第 t 步的样子 = 原数据缩小一点 + 一份噪声。t 越大，越接近纯噪声。返回（加噪后的点，加进去的噪声）。"""
    epsilon = noise.randn(*points.shape)
    keep = KEEP[t][:, None]
    return np.sqrt(keep) * points + np.sqrt(1 - keep) * epsilon, epsilon


class Model:
    """极小的去噪模型：看到（加噪后的点，第几步，标签），猜加进去的噪声是什么。
    用一层固定的随机特征加一个线性层，训练就是解一次最小二乘，不用反向传播。"""

    def __init__(self, width=1024, seed=0):
        noise = np.random.RandomState(seed)
        self.project = noise.randn(6, width) * np.array([0.7, 0.7, 2.5, 1, 1, 1])[:, None]
        self.shift = noise.uniform(0, 2 * np.pi, width)
        self.weights = None

    def features(self, x, t, labels):
        inputs = np.column_stack([x, t / T, np.eye(3)[labels]])
        return np.cos(inputs @ self.project + self.shift)

    def train(self, points, labels, noise, drop=0.2):
        t = noise.randint(0, T, len(points))
        noisy, epsilon = add_noise(points, t, noise)
        labels = np.where(noise.rand(len(points)) < drop, 0, labels)       # 两成的样本故意不给标签，让它也学会“没有提示词时怎么猜”
        F = self.features(noisy, t, labels)
        self.weights = np.linalg.solve(F.T @ F + 1e-3 * np.eye(F.shape[1]), F.T @ epsilon)
        return float(((F @ self.weights - epsilon) ** 2).mean())           # 训练目标：猜的噪声和真的噪声差多少

    def predict(self, x, t, label):
        return self.features(x, np.full(len(x), t), np.full(len(x), label)) @ self.weights


def sample(model, start, label, steps=50, guidance=1.0):
    """采样：从纯噪声出发，一步步把猜出来的噪声去掉。
    guidance 是引导强度：最后用的噪声 = 不看提示词猜的 + guidance ×（看提示词猜的 − 不看提示词猜的）。"""
    x = start.copy()
    schedule = np.linspace(T - 1, 0, steps).round().astype(int)
    for now, after in zip(schedule, list(schedule[1:]) + [-1]):
        free = model.predict(x, now, 0)
        epsilon = free + guidance * (model.predict(x, now, label) - free)
        clean = (x - np.sqrt(1 - KEEP[now]) * epsilon) / np.sqrt(KEEP[now])       # 按猜的噪声，估计干净的数据是什么
        clean = np.clip(clean, -LIMIT, LIMIT)                                    # 数据有范围（图片的像素也有），超出的截掉
        keep = KEEP[after] if after >= 0 else 1.0
        x = np.sqrt(keep) * clean + np.sqrt(1 - keep) * epsilon                  # 退回到噪声少一些的那一步
    return x


def describe(points):
    radius = np.linalg.norm(points, axis=1)
    on_ring = np.abs(radius - RADIUS) < 0.3
    return f"落在环上的 {on_ring.mean():.0%}，到原点的距离中位数 {np.median(radius):.2f}，贴着边界的 {(np.abs(points).max(axis=1) > LIMIT - 0.01).mean():.0%}"


if __name__ == "__main__":
    noise = np.random.RandomState(0)
    points, labels = make_data(20000, noise)
    model = Model()
    print("一　加噪：一个环是怎么变成噪声的")
    ring = points[labels == 2][:2000]
    for step in (0, 20, 50, 99):
        noisy, _ = add_noise(ring, np.full(len(ring), step), np.random.RandomState(2))
        print(f"第 {step:>2} 步：原数据还剩 {np.sqrt(KEEP[step]):.2f}，{describe(noisy)}")

    print("\n二　训练：让模型猜加进去的噪声")
    print(f"训练数据 20000 个点，模型猜噪声的误差 {model.train(points, labels, noise):.2f}（什么都不学、全猜 0 的话是 1.00）")

    print("\n三　同一个提示词“环”，换起始噪声")
    for seed in (1, 2, 1):
        start = np.random.RandomState(seed).randn(1, 2)
        end = sample(model, start, LABELS.index("环"))
        print(f"噪声 {seed} 号：从 ({start[0, 0]:+.2f}, {start[0, 1]:+.2f}) 出发，落在 ({end[0, 0]:+.2f}, {end[0, 1]:+.2f})，到原点 {np.linalg.norm(end):.2f}")

    start = np.random.RandomState(7).randn(2000, 2)
    print("\n四　采样步数（提示词“环”，引导强度 1）")
    for steps in (1, 2, 5, 20, 100):
        print(f"{steps:>3} 步：{describe(sample(model, start, 2, steps=steps))}")

    print("\n五　引导强度（提示词“环”，20 步）")
    for guidance in (0, 1, 2, 4, 8, 20):
        print(f"强度 {guidance:>2}：{describe(sample(model, start, 2, steps=20, guidance=guidance))}")
