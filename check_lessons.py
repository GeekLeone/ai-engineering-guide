"""Run from repository root. Check public lessons, examples and saved notebook outputs."""
import asyncio
import ast
import contextlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

for p in [Path("README.md"), *Path("src/content").glob("ch*.md")]:
    text = p.read_text(encoding="utf8")
    for url in re.findall(r'\]\(([^)]+)\)', text):
        if not url.startswith('https://'):
            assert (p.parent/url).is_file(), (p,url)
    if p.name == 'README.md':
        continue
    note = json.loads(Path("notebooks", p.stem+".ipynb").read_text(encoding="utf8"))
    cell = note["cells"][1]
    expected = ''.join(cell['outputs'][0]['text'])
    assert expected.strip() in text, p
    assert Path('examples',p.stem.replace('ch','out')+'.txt').read_text(encoding="utf8")==expected
    assert subprocess.check_output([sys.executable, '-X','utf8', 'examples/'+p.stem+'.py']).decode().replace('\r\n','\n')==expected
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        code = compile("".join(cell["source"]), p.stem, "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
        result = eval(code, {'__name__':'__main__'})
        if result is not None:
            asyncio.run(result)
    assert log.getvalue()==expected, p
    print(p.stem, 'OK')
