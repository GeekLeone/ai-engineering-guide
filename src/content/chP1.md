# 四行工单里坏了一行，还能算出有几单在等审批吗？

[课程首页](../../README.md) · [查看已运行的实验](../../notebooks/chP1.ipynb) · [在 Colab 改代码](https://colab.research.google.com/github/GeekLeone/ai-engineering-guide/blob/main/notebooks/chP1.ipynb)

你第一次接手公司的服务台。主管发来一个文本文件，只想知道一件事。“还有多少张工单在等审批？”

```text
A,待审批
缺一列
B,已批准
C,待审批
```

肉眼一看，A 和 C，一共两张。第二行有问题，应该让同事补齐。这看起来简单，可如果每天有两万行，怎样告诉程序遇到坏数据时该怎么办？

## 先让程序读懂一行

把第一行当成一张小纸条。先沿逗号把纸条撕成两半，左边放进 ticket，右边放进 state。给数据起的这两个名字就是变量。引号包住的文字叫字符串。

```python
line = "A,待审批"
ticket, state = line.split(",")
```

split 会返回一列结果。第一行正好有两个值，能分别交给两个变量。第二行没有逗号，只有一个值，Python 这时会报告 ValueError，意思是数据的值不符合这里的要求。

## 怎样让程序记住之前算到了几？

可以在纸上画一张表。左边写状态，右边记次数。Python 中这种按名字查值的表叫**字典**。另有一种容器只关心某个值有没有出现，叫集合。程序用集合列出允许的状态。

| 读到的行 | 本次动作 | 待审批 | 已批准 |
|---|---|---|---|
| A,待审批 | 第一次出现，从 0 加到 1 | 1 | 0 |
| 缺一列 | 记下行号，继续 | 1 | 0 |
| B,已批准 | 新增一种状态 | 1 | 1 |
| C,待审批 | 找到旧次数，加一 | 2 | 1 |

```python
counts[state] = counts.get(state, 0) + 1
```

读这一行时先看等号右边。get 尝试查找这个状态，以前没见过就取 0。加一以后，把结果写回等号左边对应的位置。

## 让坏行留在报告里

def 把这套做法打包成函数。以后给它另一份文件，仍能得到次数表和错误行号。for 负责逐行重复，if 负责遇到不同情况时走不同分支。try 里发生预期的格式错误时，except 把行号加到列表里，continue 直接去下一行。

```python
def count_states(file):
    allowed = {"待审批", "已批准"}
    counts, errors = {}, []
    for number, line in enumerate(file, 1):
        try:
            ticket, state = line.strip().split(",")
            if not ticket or state not in allowed:
                raise ValueError("不认识的工单")
        except ValueError:
            errors.append(number)
            continue
        counts[state] = counts.get(state, 0) + 1
    return counts, errors
```

文件用 UTF-8 读写以保留中文。with 代码块结束时会关闭文件。完整实验自动生成开头那份文件，并把它送进这个函数。直接看结果即可。

```text
状态统计 {'待审批': 2, '已批准': 1}
坏行 [2]
```

严谨的汇报应该说“已识别两张待审批，另有一行需要核对”。如果坏行本身也是待审批，真实总数就会变化。我们能给出已知数，也要把不知道的部分留下来。

## 换个条件

假如再加一行 D,处理中，你预计会出现第三种状态吗？

<details>
<summary>展开答案与判断依据</summary>

不会。当前允许的状态集合里没有“处理中”，所以第 5 行会进入错误清单。若业务确认它是新状态，应该更新集合并补一条测试。更复杂的 CSV 还会有引号和字段内逗号，本例的简单切分只适用于约定的两列格式。

</details>

**面试追问**　为什么不直接忽略所有异常？格式错误可以按行处理，但整个文件打不开时应该报告读取失败。若两者都返回空表，主管就会误以为今天没有工单。

---

[回到目录](../../README.md)　·　[下一篇 · P2](chP2.md)
