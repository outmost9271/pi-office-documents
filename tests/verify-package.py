"""Check binary delivery, four skills, upstream fidelity and public release hygiene."""
import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
expected=json.loads((root/'tests/upstream-skill-integrity.json').read_text())
for rel,digest in expected['paths'].items():
    assert hashlib.sha256((root/rel).read_bytes()).hexdigest()==digest,rel
exe=root/'cli/docx'; assert exe.stat().st_size==112343360 and exe.stat().st_mode&0o111
assert hashlib.sha256(exe.read_bytes()).hexdigest()=='e59d32f2a1ffd696bbb816015bea1f437cba4f3864e0e62f6b83df9acc55bfe6'
assert exe.read_bytes()[:4]==b'\x7fELF'
for f in root.rglob('*'):
    if f.is_file() and '.git' not in f.parts:
        assert f.suffix not in ('.gz','.zip','.tgz','.xz','.zst'),f
skills=sorted(x.name for x in (root/'skills').iterdir() if x.is_dir())
assert skills==['docx-cli','docx-render','office-workflow','soffice'],skills
assert not (root/'skills/office-documents').exists()
for name in skills: assert (root/'skills'/name/'SKILL.md').is_file()
assert 'claude-code-api-key.txt' in (root/'.gitignore').read_text()
print('完整 ELF、摘要、四个技能、上游逐字技能和无运行时压缩包：通过。')
