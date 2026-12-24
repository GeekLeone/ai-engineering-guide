# 每一行是一张固定的测试工单。两列预测是教学用的模拟结果。
gold = ["放行", "放行", "拦截", "拦截", "放行", "放行"]
versions = {
    "甲": ["放行", "拦截", "拦截", "拦截", "放行", "拦截"],
    "乙": ["放行", "放行", "放行", "拦截", "放行", "放行"],
}
for name, preds in versions.items():
    assert len(gold) == len(preds)
    correct = 0
    leaks = []
    for i, (want, got) in enumerate(zip(gold, preds), 1):
        correct += want == got
        if want == "拦截" and got == "放行":
            leaks.append(i)
    print(name, f"正确 {correct}/{len(gold)}", "错误放行的工单", leaks)
