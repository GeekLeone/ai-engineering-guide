# 同一组工单，两个版本只改一条规则。
common = "没给项目则补问；同时出现申请和进度时，"
prompts = {"v1": common + "优先申请", "v2": common + "优先查询"}
samples = [
    ("查 B 申请进度", "查询"), ("B 申请进度如何", "查询"),
    ("不查进度，直接申请 B", "申请"), ("申请 B", "申请"),
    ("查 B", "查询"), ("帮我申请", "补问"),
]

def simulate(prompt, text):
    if "B" not in text:
        return "补问"
    if "申请" in text and "进度" in text:
        return "查询" if "优先查询" in prompt else "申请"
    return "申请" if "申请" in text else "查询"

def evaluate(infer):
    previous = None
    for version, prompt in prompts.items():
        rounds = [[infer(prompt, text) for text, _ in samples] for _ in range(3)]
        scores = [sum(got == want for got, (_,want) in zip(row,samples)) for row in rounds]
        print(version, "三轮答对数", scores)
        if previous:
            for i,(text,want) in enumerate(samples):
                before = sum(r[i] == want for r in previous)
                now = sum(r[i] == want for r in rounds)
                if before != now:
                    print("退化" if now < before else "改善", i+1, text, before, "→", now)
        previous = rounds

print("数据 tickets-v1 | 模型 mock-v1 | 评分 exact-v1")
evaluate(simulate)
