from dataclasses import dataclass

@dataclass(frozen=True)
class Event:
    ticket: str
    version: int
    time: str
    state: str

def parse(row: dict) -> Event:
    e = Event(row["id"], row["version"], row["time"], row["state"])
    if type(e.version) is not int or e.version < 1:
        raise ValueError("版本无效")
    if not all(isinstance(s, str) and s.strip() for s in (e.ticket,e.time,e.state)):
        raise ValueError("文本字段无效")
    return e

def restore(rows):
    current, errors = {}, []
    for i, row in enumerate(rows, 1):
        try:
            e = parse(row)
        except (KeyError, ValueError, TypeError) as err:
            errors.append((i, type(err).__name__))
            continue
        version, states = current.get(e.ticket, (0, set()))
        if e.version > version:
            current[e.ticket] = (e.version, {e.state})
        elif e.version == version:
            states.add(e.state)
    result = {k: (v, next(iter(s)) if len(s) == 1 else "冲突待核对")
              for k, (v, s) in current.items()}
    return result, errors

base = {"id":"A", "version":2, "time":"09:00:00", "state":"已批准"}
rows = [base, dict(base, version=1, state="待审批"), dict(base, trace="r3"), {"id":"B"}]
print(restore(rows))
print(restore(rows+[dict(base, state="已拒绝")]))
assert restore(rows[:2])[0]["A"] == (2,"已批准")
assert restore(rows[:3]) == restore(rows[:1])
assert restore(rows)[1] == [(4, "KeyError")]
