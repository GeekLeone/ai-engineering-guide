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

for p in [Path("README.md"), Path("diagnosis.md"), *Path("src/content").glob("ch*.md")]:
    text = p.read_text(encoding="utf8")
    for url in re.findall(r'\]\(([^)]+)\)', text):
        if not url.startswith('https://'):
            assert (p.parent/url).is_file(), (p,url)
    assert '@@' not in text, p
    if p.name in ('README.md', 'diagnosis.md'):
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

# The readable route is a continuous prefix of the syllabus. Previews stay separate.
catalog = json.loads(Path('src/content/catalog.json').read_text(encoding='utf8'))
chapters = [item for item in catalog if not item['编号'].startswith('E')]
route = [item['编号'] for item in chapters if item['进度'] == '已开放']
assert route == [item['编号'] for item in chapters[:len(route)]]
readme = Path('README.md').read_text(encoding='utf8')
assert '(diagnosis.md)' in readme
for item in catalog:
    number = item['编号']
    lesson = Path('src/content/ch' + number + '.md')
    available = item['进度'] in ('已开放', '试读')
    assert lesson.exists() == available == (f'({lesson})' in readme), number
    assert f"{number} · {item['主题']}" in readme
    if number in route:
        nav = lesson.read_text(encoding='utf8').split('\n---\n')[-1]
        following = route[route.index(number)+1:][:1]
        assert re.findall(r'下一篇 · ([A-Z0-9]+)', nav) == following, number
        for target in following:
            assert f'(ch{target}.md)' in nav
