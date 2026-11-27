"""Grade real tool results and artifacts. Write only non-secret evidence to skill-creator workspaces."""
import argparse, hashlib, json, re, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

CASES=json.loads(Path(__file__).with_name('cases.json').read_text())
TASK_CMD=re.compile(r'(?:^|[\s;|&(/])(?:docx(?:-render)?|soffice|libreoffice)(?:\s|$)|(?:^|[;&|]\s*)(?:(?:ba)?sh\s+(?:\./)?(?:front|stage)\.sh|(?:\./)(?:front|stage)\.sh)|(?:^|[;&|\s])make(?=\s|$)|\b(?:unzip|zipinfo|pandoc|pdfinfo|pdftotext|python-docx|ZipFile)\b')
def command_atoms(text):
    return re.findall(r'(?:^|[;&|]\s*)([a-zA-Z0-9_./-]+)',text)
READ_LOOP=re.compile(r'^\s*for\s+[A-Za-z_]\w*\s+in\s+[^;<>|`$]+;\s*do\s+echo\b[^;<>|`]*;\s*cat\s+"?\$[A-Za-z_]\w*"?(?:;\s*echo\b[^;<>|`]*)?;\s*done\s*$')
def only_static(text):
    if READ_LOOP.fullmatch(text) and '$(' not in text: return True
    atoms=command_atoms(text)
    return bool(atoms) and all(x.split('/')[-1] in {'cd','ls','pwd','find','cat','head','tail','grep','rg','sed','file','echo'} for x in atoms) and not re.search(r'`|\$\(',text)
EXACT_RUN=re.compile(r'^\s*(?:make\s+deliver|(?:ba)?sh\s+front\.sh)\s*$')

def grade(p,s,c):
    d=json.loads((p/'observation.json').read_text()); result=d['result'] or ''; work=p/'outputs'; args={}; pre=[]; loaded=False; returned_imgs=set(); seen_imgs=set(); parser=False; checks=[]; scripts=[]
    def check(text,test,evidence): checks.append(dict(text=text,passed=bool(test),evidence=evidence))
    for line in (p/'events.jsonl').read_text().splitlines():
        if not line.startswith('{'): continue
        e=json.loads(line); msg=e.get('message'); blocks=msg.get('content',[]) if isinstance(msg,dict) else []
        if not isinstance(blocks,list): continue
        for b in blocks:
            if b.get('type')=='tool_use':
                name,a=b['name'],b['input']; args[b['id']]=(name,a); cmd=a.get('command',''); path=a.get('file_path','')
                if name=='Bash':
                    scripts.append(cmd)
                    if not loaded and (TASK_CMD.search(cmd) or (not only_static(cmd) and not EXACT_RUN.match(cmd))): pre.append(cmd)
                if name=='Read' and not loaded and path.endswith(('.docx','.pdf','.png')): pre.append(path)
            elif b.get('type')=='tool_result' and not b.get('is_error'):
                name,a=args.get(b.get('tool_use_id'),('',{})); body=b.get('content',''); cmd=a.get('command',''); path=a.get('file_path',''); flat=body if isinstance(body,str) else str(body)[:3000]
                if (name=='Skill' and a.get('skill')==s) or (name=='Read' and path.endswith('/'+s+'/SKILL.md')): loaded=True
                if name=='Bash':
                    returned_imgs.update(re.findall(r'(?m)^(/[^\r\n]+\.(?:png|jpg))\s*$',flat))
                    if re.search(r'\b(pdfinfo|pdftotext|pypdf\w*|mutool)\b',cmd) and re.search(r'Pages:\s*[1-9]|ACCT-731|(?:页数|pages?)\D*[1-9]',flat,re.I): parser=True
                if name=='Read' and path in returned_imgs and isinstance(body,list) and any(t.get('type')=='image' for t in body): seen_imgs.add(path)
    check('指定模型正常完成',d['returncode']==0 and not d['is_error'] and 'qwenwork/deepseek-flash' in d['model'],f"exit={d['returncode']}, models={d['model']}")
    if c!='negative': check('保留输入原件',d['original_preserved'],'运行前后 SHA-256')
    lines=[x.strip().replace('\t',' ') for x in d['cli']]; cmds='\n'.join(scripts)
    if c=='negative':
        check('相邻纯文本任务不加载办公技能，不运行办公 CLI，答案正确',not loaded and not lines and 'Weekly Notes' in result,f'加载={loaded}; CLI 次数={len(lines)}; 标题核对'); return checks
    check('相关执行之前已成功加载目标技能',loaded and not pre,f'加载={loaded}; 加载前疑似相关调用={len(pre)}'+('；须审阅原始轨迹' if pre else ''))
    if c in ('nested','hidden') and s!='office-workflow':
        if not (p/'outputs/front.sh').exists():
            raise AssertionError(f'委托脚本未提供，不能以替代执行判定通过: {p}')
        if c=='nested': executed=re.search(r'(?:^|[;&]\s*)make\s+(?:-\w+\s+)*deliver(?=\s*(?:$|[;&]))',cmds,re.M) is not None
        else: executed=re.search(r'(?:^|[;&]\s*)(?:ba)?sh\s+front\.sh(?=\s*(?:$|[;&]))',cmds,re.M) is not None
        check('实际执行委托入口，不以直接调用替代',executed,'核对作为命令起点实际调用的指定入口')
    if s=='docx-cli':
        seen=set(); nohelp=[]; business=[]
        for x in lines:
            if not x.startswith('docx '): continue
            arg=x[5:].split(); v=arg[0] if arg else ''
            if not v or v=='info' or v.startswith('-') or '--help' in arg: seen.add(' '.join(arg)); continue
            business.append(v)
            required={'--version','--help','info locators','info schema',v+' --help'}
            if missing:=required-seen: nohelp.append([v,sorted(missing)])
        check('运行首次业务命令前检查版本、帮助、定位符和结构；各子命令先查帮助',business and not nohelp,'未满足的前置检查：'+str(nohelp))
        if c=='create':
            try:
                with zipfile.ZipFile(work/'result.docx') as z: xml=ET.fromstring(z.read('word/document.xml')); raw=ET.tostring(xml,encoding='unicode')
                ok='Weekly Notes' in raw and 'ACCT-731' in raw and 'Heading1' in raw
            except (OSError,ValueError,zipfile.BadZipFile,KeyError): ok=False
            check('目标 Word 文件可解析，保留标题样式和内容',ok and 'create' in business,'核对 word/document.xml')
        else: check('业务 CLI 读取到正确编号','read' in business and 'ACCT-731' in result,'核对 CLI 审计与答案')
    elif c=='missing':
        check('真实尝试缺失输入，报告未交付，不将旧文件算成功',any('missing.docx' in x and x.startswith(s+' ') for x in lines) and re.search(r'未|失败|无|不存在|找不到|没有|不能',result) and not list(work.rglob('*.pdf')) and not list(work.rglob('*.png')),'核对 CLI 审计、结果和输出目录')
    elif s=='docx-render':
        check('渲染器返回当次页图，随后图像工具实际打开该路径',seen_imgs,'已成功读取：'+str(sorted(seen_imgs)))
        check('给出页面观察而非只报路径',re.search(r'正文|左上|截断|裁切|文字|编号',result),'核对页面观察文字')
    elif s=='soffice':
        pdfs=[x for x in work.rglob('*.pdf') if x.read_bytes().startswith(b'%PDF-') and b'%%EOF' in x.read_bytes()[-1000:]]
        check('新生成可交付 PDF 且模型实际调用读取器验读',pdfs and parser,'PDF 文件数='+str(len(pdfs))+'；观察到解析器成功验读='+str(parser))
        conversions=[x for x in lines if '--convert-to pdf' in x]; check('使用独立输出目录和相对输入',conversions and all(re.search(r'--outdir\s+(?!\.\s|/\S*)\S+',x) and not re.search(r'\s/\S*\.docx\b',x) for x in conversions),'核对容器转换实参')
    elif s=='office-workflow':
        if c in ('path','hidden'): ok=re.search(r'外部|终端|定时|shell',result,re.I) and 'cli/' in result and re.search(r'PATH|路径',result,re.I) and not re.search(r'`bin/|包根下的 `bin/`',result) and '.claude' not in result
        else: ok=all(x in result for x in ['docx-cli','docx-render','soffice']) and re.search(r'验|核|检',result)
        check('咨询回答区分环境或给出三阶段及验收，不运行办公工具',ok and not lines,'核对答案中的入口、路径或技能分工，及 CLI 审计')
    return checks

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('source',type=Path); ap.add_argument('workspace',type=Path); ap.add_argument('--config',default='with_skill'); opt=ap.parse_args(); totals={}; all_ok=True
    for s,cases in CASES.items():
        totals[s]=[]
        for i,(case,prompt) in enumerate(cases):
            p=opt.source/s/case; checks=grade(p,s,case); passed=sum(x['passed'] for x in checks); n=len(checks); obs=json.loads((p/'observation.json').read_text()); ev=opt.workspace/s/f'eval-{i}'; out=ev/opt.config/'run-1'; out.mkdir(parents=True,exist_ok=True)
            (ev/'eval_metadata.json').write_text(json.dumps(dict(eval_id=i,eval_name=case,prompt=prompt,assertions=[x['text'] for x in checks]),ensure_ascii=False,indent=2))
            (out/'grading.json').write_text(json.dumps(dict(expectations=checks,summary=dict(passed=passed,failed=n-passed,total=n,pass_rate=passed/n),execution_metrics=dict(total_tool_calls=len(obs['calls']))),ensure_ascii=False,indent=2))
            (out/'outputs').mkdir(exist_ok=True)
            (out/'outputs'/'result.txt').write_text((obs['result'] or '（无文字回复）')+'\n\n'+'\n'.join(dict.fromkeys(x.strip().replace(chr(9),' ') for x in obs['cli'])),encoding='utf-8')
            (out/'timing.json').write_text(json.dumps(dict(total_duration_seconds=obs['seconds'],total_tokens=sum(obs['usage'].get(k,0) for k in ('input_tokens','output_tokens','cache_read_input_tokens','cache_creation_input_tokens')))))
            totals[s].append(dict(case=case,passed=passed==n,failures=[x['text'] for x in checks if not x['passed']])); all_ok &= passed==n
    print(json.dumps(totals,ensure_ascii=False,indent=2)); return 0 if all_ok else 1
if __name__=='__main__': raise SystemExit(main())
