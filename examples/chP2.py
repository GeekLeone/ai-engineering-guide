from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
import sys

with TemporaryDirectory() as folder:
    root = Path(folder)
    def command(*args):
        return run(args, cwd=root, check=True, capture_output=True, text=True)

    command(sys.executable, "-m", "venv", "--without-pip", ".venv")
    exe = root / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    command("git", "init", "-q")
    rule = root / "rule.py"
    rule.write_text("def eligible(years):\n    return years > 1\n")
    command("git", "add", "rule.py")
    check = "from rule import eligible; assert not eligible(0); assert eligible(1); assert eligible(2)"
    first = run([exe, "-c", check], cwd=root, capture_output=True)
    assert first.returncode != 0 and b"AssertionError" in first.stderr
    print("修改前：边界测试失败")
    rule.write_text(rule.read_text().replace("> 1", ">= 1"))
    for line in command("git", "diff", "--", "rule.py").stdout.splitlines():
        if line.startswith(("- ", "+ ")):
            print(line)
    command(exe, "-c", check)
    print("修改后：3 个测试通过")
