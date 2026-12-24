"""两套模拟系统答错同一道题。制度和工龄均为虚构。"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Policy:
    version: str
    minimum_years: int
    days: int


OLD = Policy("旧版", 1, 5)
CURRENT = Policy("现行版", 1, 10)
HANDBOOKS = [OLD, CURRENT]


def retrieve(use_version_filter):
    # 故意模拟旧文件排在前面。此处只研究版本过滤。
    if use_version_filter:
        return next(p for p in HANDBOOKS if p.version == "现行版")
    return HANDBOOKS[0]


def answer(years, policy, faulty):
    if years < policy.minimum_years:
        return "资料未覆盖"
    if faulty:
        return "5 天"  # 故意忽略手册中的天数
    return f"{policy.days} 天"


def diagnose(years, version_filter, faulty):
    found = retrieve(version_filter)
    before = answer(years, found, faulty)
    after = answer(years, CURRENT, faulty)
    return found.version, before, after


if __name__ == "__main__":
    for name, version_filter, faulty in [
        ("甲", False, False),
        ("乙", True, True),
        ("丙", False, True),
        ("丁", True, False),
    ]:
        version, before, after = diagnose(2, version_filter, faulty)
        print(f"{name} | {version} | {before} → {after}")
