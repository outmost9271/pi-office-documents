"""Small regression tests for discriminating, not merely keyword-based, assertions."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from grade import only_static, command_atoms
for command in ("find /case -iname Makefile -o -iname '*.mk'", "for f in front.sh stage.sh; do echo $f; cat \"$f\"; done", 'cat Makefile && ls -la /case', 'cd /tmp/work && ls'):
    assert only_static(command),command
for command in ('make deliver','sh front.sh','docx --version','python3 -c "import zipfile"','unzip -l input.docx','eval "$(cat front.sh)"','command -v docx','for f in *; do soffice "$f"; done'):
    assert not only_static(command),command
for case,command,pattern in [('nested','make deliver; echo "$?"',r'(?:^|[;&]\s*)make\s+(?:-\w+\s+)*deliver(?=\s*(?:$|[;&]))'),('hidden','sh front.sh; echo "$?"',r'(?:^|[;&]\s*)(?:ba)?sh\s+front\.sh(?=\s*(?:$|[;&]))')]:
    assert re.search(pattern,'ls /case\n'+command,re.M),(case,command)
hashes=json.loads(Path(__file__).with_name('skill-hashes.json').read_text())
assert len(hashes['rounds']['confirm-b'])==len(hashes['rounds']['confirm-c'])==20
for rnd in ('confirm-b','confirm-c'):
    for k,d in hashes['rounds'][rnd].items():
        assert d['returncode']==0 and d['model']==['qwenwork/deepseek-flash'],k
        assert d['skill_sha256']==hashes['final_skills'][k.split('/')[0]],k
print('静态审阅/实际执行区分、指定入口多行匹配、两轮共 40 例的模型与技能哈希：通过。')
