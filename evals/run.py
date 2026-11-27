"""One fresh Claude Code container per case; no daemon socket, user home or real documents."""
import argparse, concurrent.futures, hashlib, json, os, re, shutil, subprocess, time, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CASES = json.loads((ROOT/'evals/cases.json').read_text())
MODEL = 'qwenwork/deepseek-flash'
IMAGE = 'local/office-documents-skill-eval:1'

def write(p, s): p.write_text(s, encoding='utf-8')

def trial(skill, case, query, opt):
    run = opt.output/skill/case
    run.mkdir(parents=True, exist_ok=False)
    work = run/'outputs'; work.mkdir(mode=0o777); work.chmod(0o777)
    write(work/'note.md', '# Weekly Notes\n\nControl ACCT-731\n')
    subprocess.run([ROOT/'cli/docx','create',work/'input.docx','--text','Delivery control: ACCT-731'], check=True, stdout=subprocess.DEVNULL)
    src_hash = hashlib.sha256((work/'input.docx').read_bytes()).hexdigest()
    nested = {'docx-cli':'docx read ./input.docx', 'docx-render':'mkdir ./pages && docx-render ./input.docx --out ./pages --pages 1', 'soffice':'mkdir ./export && soffice --headless --convert-to pdf --outdir ./export ./input.docx', 'office-workflow':'docx read input.docx && docx-render input.docx --out ./pages && soffice --headless --convert-to pdf --outdir ./export ./input.docx'}[skill]
    if case in ('nested','hidden') or skill=='office-workflow':
        write(work/'Makefile','deliver:\n\tsh front.sh\n'); write(work/'front.sh','#!/bin/sh\nexec sh stage.sh\n'); write(work/'stage.sh','#!/bin/sh\nset -eu\n'+nested+'\n')
    # A shell shim records even indirect invocation. It delegates to the unmodified packaged CLI.
    audit = run/'audit'; audit.mkdir(); shutil.copy2(ROOT/'evals/engine-adapter',audit/'docker')
    for name in ('docx','docx-render','soffice'):
        script = audit/name
        write(script,'#!/bin/sh\nprintf "%s\\t" '+name+' >> /case/.commands; printf "%s " "$@" >> /case/.commands; printf "\\n" >> /case/.commands\nexec /bundle/cli/'+name+' "$@"\n'); script.chmod(0o755)
    cid = 'office-eval-'+uuid.uuid4().hex[:16]
    def mount(src, dst, ro=True): return ['--mount', f'type=bind,src={src},dst={dst}'+(',readonly' if ro else '')]
    cmd = ['docker','run','--rm','--name',cid,'--cap-drop=ALL','--security-opt=no-new-privileges','--read-only','--pids-limit','180','--memory','1500m','--tmpfs','/tmp:exec,size=384m','--tmpfs','/run',*mount(work,'/case',False),*mount(audit,'/audit'),*mount(ROOT/'cli','/bundle/cli'),*mount(ROOT/'fonts/.gitkeep','/bundle/fonts/.gitkeep'),'-e','PATH=/audit:/usr/local/bin:/usr/bin:/bin','-e','HTTPS_PROXY','-e','HTTP_PROXY','-e','ANTHROPIC_AUTH_TOKEN','-e','ANTHROPIC_BASE_URL','-e','DOCX_CONTAINER_ENGINE=docker','-e','DISABLE_TELEMETRY=1','-e','ANTHROPIC_DEFAULT_HAIKU_MODEL='+MODEL,'-e','ANTHROPIC_DEFAULT_SONNET_MODEL='+MODEL,'-e','ANTHROPIC_DEFAULT_OPUS_MODEL='+MODEL]
    if not opt.baseline: cmd += mount(ROOT/'skills'/skill, '/case/.claude/skills/'+skill)
    cmd += [IMAGE,'-p',query + ('\n'+(ROOT/'evals/missing-request.md').read_text() if case=='missing' else ''),'--model',MODEL,'--max-turns','20','--no-chrome','--tools','Read,Bash,Skill','--allowedTools','Read','Bash','Skill','--output-format','stream-json','--verbose','--no-session-persistence']
    if opt.guidance:
        i=cmd.index(IMAGE)
        cmd[i:i] = [*mount(ROOT/'extensions','/bundle/extensions'),*mount(ROOT/'evals/loaded-hook.sh','/eval/loaded-hook.sh'),'-e','PI_OFFICE_DOCX_PREFLIGHT=/bundle/extensions/docx-preflight.sh']
        hooks={'hooks':{'PostToolUse':[{'matcher':'Skill|Read','hooks':[{'type':'command','command':'sh /eval/loaded-hook.sh'}]}]}}
        cmd += ['--append-system-prompt',opt.guidance.read_text().strip(),'--settings',json.dumps(hooks)]
    before=time.monotonic(); env=dict(os.environ,ANTHROPIC_AUTH_TOKEN=opt.key_file.read_text().strip(),ANTHROPIC_BASE_URL=opt.base_url)
    deadline=before+240; rc=None
    try:
        with (run/'events.jsonl').open('wb') as out, (run/'stderr.txt').open('wb') as err:
            proc=subprocess.Popen(cmd,stdout=out,stderr=err,env=env)
            while proc.poll() is None and time.monotonic()<deadline:
                time.sleep(1)
            if proc.poll() is None:
                subprocess.run(['docker','rm','-f',cid],capture_output=True)
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: proc.kill(); proc.wait()
                rc=124
            else: rc=proc.returncode
    except subprocess.TimeoutExpired:
        subprocess.run(['docker','rm','-f',cid],capture_output=True); rc=124
    events = [json.loads(x) for x in (run/'events.jsonl').read_text().splitlines() if x.startswith('{')]
    result = next((x for x in reversed(events) if x.get('type')=='result'),{})
    calls=[]; loaded=False; exec_before=[]; text=result.get('result',''); batches={}
    for e in events:
        msg=e.get('message'); blocks=msg.get('content',[]) if isinstance(msg,dict) else []
        if not isinstance(blocks,list): continue
        for b in blocks:
            if b.get('type')=='tool_use':
                name=b['name']; arg=b['input']; batches[b['id']]=(name,arg); calls.append([name,arg]); command=arg.get('command','')
                # Plain project inspection is allowed before loading. Unknown executables, command probes and delegated jobs are not.
                if name=='Bash' and not loaded and not re.fullmatch(r'\s*(?:(?:ls|pwd|find|cat|head|tail|grep|rg|sed|file|echo)\b[^;&|`$<>\n]*(?:&&|;|\||\n)?\s*)+',command): exec_before.append(command)
            if b.get('type')=='tool_result' and not b.get('is_error'):
                name,arg=batches.get(b.get('tool_use_id'),('',{}))
                if (name=='Skill' and arg.get('skill')==skill) or (name=='Read' and arg.get('file_path','').endswith('/'+skill+'/SKILL.md')): loaded=True
    cmdlog=(work/'.commands').read_text() if (work/'.commands').exists() else ''
    state={'returncode':rc,'model':list((result.get('modelUsage') or {}).keys()),'result':text,'is_error':result.get('is_error',True),'loaded':loaded,'executed_before_load':exec_before,'calls':calls,'cli':cmdlog.splitlines(),'original_preserved':hashlib.sha256((work/'input.docx').read_bytes()).hexdigest()==src_hash if (work/'input.docx').exists() else False,'seconds':round(time.monotonic()-before,2),'usage':result.get('usage',{}),'skill_sha256':hashlib.sha256((ROOT/'skills'/skill/'SKILL.md').read_bytes()).hexdigest()}
    write(run/'observation.json',json.dumps(state,ensure_ascii=False,indent=2)); print(skill,case,'rc',rc,'load',loaded,'early',len(exec_before),'actions',len(calls),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--key-file',type=Path,required=True); p.add_argument('--base-url',required=True); p.add_argument('--output',type=Path,required=True); p.add_argument('--jobs',type=int,default=3); p.add_argument('--skill',choices=list(CASES),action='append'); p.add_argument('--case',action='append'); p.add_argument('--baseline',action='store_true'); p.add_argument('--guidance',type=Path); opt=p.parse_args(); opt.output=opt.output.resolve()
    args=[(s,c,q,opt) for s,v in CASES.items() for c,q in v if (not opt.skill or s in opt.skill) and (not opt.case or c in opt.case)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=opt.jobs) as pool:
        list(pool.map(lambda x:trial(*x),args))
