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
    for url in re.findall(r'\]\(([^)]+)\)', re.sub(r'```.*?```', '', text, flags=re.S)):      # 代码块里的不是链接
        if not url.startswith('https://'):
            assert (p.parent/url).is_file(), (p,url)
    assert '@@' not in text, p
    if p.name in ('README.md', 'diagnosis.md'):
        continue
    note = json.loads(Path("notebooks", p.stem+".ipynb").read_text(encoding="utf8"))
    cell = note["cells"][1]
    expected = ''.join(cell['outputs'][0]['text'])
    # 输出可以分几段贴在正文的不同小节里，但每一段都要原样出现
    for part in expected.strip().split('\n\n'):
        assert part in text, (p, part[:30])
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

# 台账、课程首页和章末导航要对得上。进度：新稿、旧稿、基础这三种有文件，未写的没有。
catalog = json.loads(Path('src/content/catalog.json').read_text(encoding='utf8'))
readme = Path('README.md').read_text(encoding='utf8')
assert '(diagnosis.md)' in readme
ready = [item['编号'] for item in catalog if item['进度'] != '未写']
for item in catalog:
    number = item['编号']
    lesson = Path('src/content/ch' + number + '.md')
    assert item['进度'] in ('新稿', '旧稿', '基础', '未写'), number
    assert (item['进度'] == '基础') == number.startswith('P'), number
    link = '(' + lesson.as_posix() + ')'
    assert lesson.exists() == (number in ready) == (link in readme), number
    if not number.startswith('P'):
        assert f"{number} · {item['主题']}" in readme, number
    if number in ready:
        # 下一篇指向同一组里下一篇有稿子的：主线、进阶专题、模型知识、编程基础各是一组。
        kind = lambda n: n[0] if n[0].isalpha() else '主线'
        group = [n for n in ready if kind(n) == kind(number)]
        nav = lesson.read_text(encoding='utf8').replace('\r\n', '\n').split('\n---\n')[-1]
        following = group[group.index(number)+1:][:1]
        assert re.findall(r'下一篇 · ([A-Z0-9]+)', nav) == following, number
        for target in following:
            assert f'(ch{target}.md)' in nav
print('台账 OK')
