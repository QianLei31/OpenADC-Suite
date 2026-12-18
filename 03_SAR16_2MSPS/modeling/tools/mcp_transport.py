"""File-queue client for the configured official MathWorks MCP stdio server.

This file never starts MATLAB directly and never imports MATLAB Engine/COM.
Every MATLAB operation is an MCP tools/call request to the configured server.
"""
import json, os, queue, subprocess, threading, time, tomllib, traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IPC = ROOT / 'tools' / 'mcp_session'
for name in ['requests', 'responses']:
    (IPC / name).mkdir(parents=True, exist_ok=True)
config = tomllib.loads((Path.home()/'.codex/config.toml').read_text(encoding='utf-8-sig'))['mcp_servers']['matlab']
proc = subprocess.Popen([config['command'], *config.get('args', [])],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    text=True, encoding='utf-8', env={**os.environ, **config.get('env', {})},
    creationflags=subprocess.CREATE_NO_WINDOW)
messages = queue.Queue()
def read_messages():
    for line in proc.stdout:
        try: messages.put(json.loads(line))
        except json.JSONDecodeError: pass
def read_errors():
    with (IPC/'server_stderr.log').open('a', encoding='utf-8') as log:
        for line in proc.stderr:
            log.write(line); log.flush()
threading.Thread(target=read_messages, daemon=True).start()
threading.Thread(target=read_errors, daemon=True).start()
seq = 0
def send(method, params, notification=False):
    global seq
    seq += 1
    msg = {'jsonrpc':'2.0', 'method':method, 'params':params}
    if not notification: msg['id'] = seq
    proc.stdin.write(json.dumps(msg)+'\n'); proc.stdin.flush()
    if notification: return None
    deadline = time.monotonic()+7200
    while time.monotonic()<deadline:
        result = messages.get(timeout=max(.1, deadline-time.monotonic()))
        if 'method' in result and 'id' in result:
            response={'jsonrpc':'2.0','id':result['id'],'result':{}}
            if result['method']=='roots/list':
                response['result']={'roots':[{'uri':ROOT.as_uri(),'name':ROOT.name}]}
            proc.stdin.write(json.dumps(response)+'\n'); proc.stdin.flush()
        if result.get('id')==seq and 'method' not in result:
            if 'error' in result: raise RuntimeError(result['error'])
            return result['result']
    raise TimeoutError(method)
try:
    init=send('initialize', {'protocolVersion':'2024-11-05','capabilities':{'roots':{'listChanged':False}},'clientInfo':{'name':'sar16-mcp-transport','version':'1.0'}})
    send('notifications/initialized',{},True)
    tool_list=send('tools/list',{})
    (IPC/'connection.json').write_text(json.dumps({'pid':os.getpid(),'initialize':init,'tools':tool_list},indent=2),encoding='utf-8')
    while not (IPC/'STOP').exists():
        for request in sorted((IPC/'requests').glob('*.json')):
            output=IPC/'responses'/request.name
            if output.exists(): continue
            try:
                task=json.loads(request.read_text(encoding='utf-8-sig'))
                answer=send(task.get('method','tools/call'),task['params'])
            except Exception:
                answer={'isError':True,'transportError':traceback.format_exc()}
            temp=output.with_suffix('.tmp')
            temp.write_text(json.dumps(answer,ensure_ascii=False,indent=2),encoding='utf-8')
            temp.replace(output)
        time.sleep(.2)
finally:
    proc.stdin.close()
    try: proc.wait(timeout=20)
    except subprocess.TimeoutExpired: proc.terminate()
