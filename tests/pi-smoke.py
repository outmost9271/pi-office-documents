"""Exercise the real Pi loader and bash tool using a deterministic local model stub (no credentials)."""
import json, os, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

pkg=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parents[1]
pi=os.environ.get('PI_TEST_EXECUTABLE','pi')  # use the real binary, not a wrapper overriding PI_CODING_AGENT_DIR
seen=[]
class Model(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_POST(self):
        payload=json.loads(self.rfile.read(int(self.headers['Content-Length']))); seen.append(payload)
        self.send_response(200); self.send_header('Content-Type','text/event-stream'); self.end_headers()
        if len(seen)==1:
            d={'role':'assistant','tool_calls':[{'index':0,'type':'function','id':'read_skill','function':{'name':'read','arguments':json.dumps({'path':str(pkg/'skills/docx-cli/SKILL.md')})}}]}; end='tool_calls'
        elif len(seen)==2:
            d={'role':'assistant','tool_calls':[{'index':0,'type':'function','id':'call_office','function':{'name':'bash','arguments':json.dumps({'command':"for t in docx docx-render soffice; do command -v \"$t\"; done; sh -c 'docx --version'"})}}]}; end='tool_calls'
        else: d={'role':'assistant','content':'complete'}; end='stop'
        for delta,stop in [(d,None),({},end)]:
            self.wfile.write(b'data: '+json.dumps({'id':'local','object':'chat.completion.chunk','model':'stub','choices':[{'index':0,'delta':delta,'finish_reason':stop}]}).encode()+b'\n\n')
        self.wfile.write(b'data: [DONE]\n\n')
with tempfile.TemporaryDirectory() as t, HTTPServer(('127.0.0.1',0),Model) as srv:
    td=Path(t); agent=td/'agent'; agent.mkdir(); (agent/'models.json').write_text(json.dumps({'providers':{'test-office':{'baseUrl':f'http://127.0.0.1:{srv.server_port}/v1','api':'openai-completions','apiKey':'local-test-not-a-secret','models':[{'id':'stub','name':'stub','reasoning':False,'input':['text'],'contextWindow':32768,'maxTokens':2048}]}}})); (agent/'settings.json').write_text(json.dumps({'packages':[str(pkg)],'defaultProjectTrust':'no'}))
    th=threading.Thread(target=srv.serve_forever,daemon=True); th.start()
    env=dict(os.environ,PI_CODING_AGENT_DIR=str(agent),NO_PROXY='127.0.0.1,localhost',no_proxy='127.0.0.1,localhost'); proc=subprocess.run([pi,'--offline','--no-session','--model','test-office/stub','-p','Check the isolated bash path.'],cwd=td,env=env,capture_output=True,text=True,timeout=40); srv.shutdown()
    assert proc.returncode==0 and len(seen)==3,(proc.returncode,proc.stderr[-1500:],len(seen))
    system=json.dumps(seen[0]['messages'],ensure_ascii=False); assert all(str(pkg/'skills'/s/'SKILL.md') in system for s in ('docx-cli','docx-render','soffice','office-workflow')); assert 'office_document_workflows' in system
    skill_result='\n'.join(str(m['content']) for m in seen[1]['messages'] if m['role']=='tool'); assert 'PI_OFFICE_DOCX_PREFLIGHT' in skill_result,skill_result
    actual='\n'.join(str(m['content']) for m in seen[2]['messages'] if m['role']=='tool'); assert all(str(pkg/'cli'/name) in actual for name in ('docx','docx-render','soffice')) and 'docx 0.25.0' in actual,actual
    print('Pi 实际发现四个技能、技能加载后提醒生效；bash 优先解析包内三个 CLI，子 shell 能运行完整二进制。')
