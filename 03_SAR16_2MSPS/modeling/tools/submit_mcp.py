"""Submit an actual MathWorks MCP request; print completed tool output.

Usage: python submit_mcp.py NAME MATLAB_CODE
       python submit_mcp.py NAME --file ABSOLUTE_M_SCRIPT
       python submit_mcp.py NAME --test ABSOLUTE_TEST_M_FILE
       python submit_mcp.py NAME --check ABSOLUTE_M_FILE
Queue processing runs in mcp_transport.py. No MATLAB alternative route.
"""
import json,sys,time
from pathlib import Path
r=Path(__file__).resolve().parents[1]; q=r/'tools/mcp_session'
name=sys.argv[1]; command=sys.argv[2]
if command in ['--file','--test','--check']:
    tool={'--file':'run_matlab_file','--test':'run_matlab_test_file','--check':'check_matlab_code'}[command]
    args={'script_path':str(Path(sys.argv[3]).resolve())}
else:
    tool='evaluate_matlab_code'; args={'code':command,'project_path':str(r)}
p=q/'requests'/f'{name}.json'; out=q/'responses'/p.name
if p.exists(): raise RuntimeError('Use a new request name to avoid replaying a mutation.')
p.write_text(json.dumps({'params':{'name':tool,'arguments':args}}),encoding='utf-8')
print('Submitted MCP '+tool+': '+name,flush=True)
while not out.exists(): time.sleep(.5)
reply=json.loads(out.read_text(encoding='utf-8'))
for c in reply.get('content',[]):
    if c.get('type')=='text': print(c['text'],flush=True)
if reply.get('isError') or reply.get('transportError'):
    print(json.dumps(reply,ensure_ascii=False));sys.exit(1)
