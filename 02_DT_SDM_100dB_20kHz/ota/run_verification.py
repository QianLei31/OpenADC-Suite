import json
from pathlib import Path
import run_ota as r
from verify_ota import switched

points=[('tt',1.8,27),('ss',1.62,125),('ff',1.98,-40)]
rows=[]
for corner,supply,temp in points:
    for name,fn in [('capacitive_feedback',r.feedback),('switched_integrator',switched)]:
        try:
            result=fn(corner=corner,supply=supply,temp=temp)
            result['test']=name;result['status']='completed';rows.append(result)
            print(json.dumps(result),flush=True)
        except Exception as e:
            rows.append({'test':name,'corner':corner,'supply_V':supply,'temperature_C':temp,
                         'status':'failed','error':str(e)})
            print(json.dumps(rows[-1]),flush=True)
(r.ROOT/'results/dynamic_verification.json').write_text(json.dumps(rows,indent=2))
