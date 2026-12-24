from tempfile import TemporaryDirectory
from pathlib import Path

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

with TemporaryDirectory() as folder:
    path = Path(folder) / "tickets.txt"
    path.write_text("A,待审批\n缺一列\nB,已批准\nC,待审批\n", encoding="utf8")
    with path.open(encoding="utf8") as source:
        counts, errors = count_states(source)
    print("状态统计", counts)
    print("坏行", errors)
