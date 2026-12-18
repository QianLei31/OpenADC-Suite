import json
import run_ota as r
base=r.ROOT/'candidates';rows=[]
for tag in ['ln_i2_w1','ln_i4_w1','ln_i4_w2','ln_i4_w4']:
    for cap in ([10,20] if tag=='ln_i2_w1' else [30,60,100]):
        text=(base/f'{tag}.spi').read_text().replace('.ends ota_stage1',
             f'* Explicit output shunt compensation, per side\nCCOMPP voutp vss {cap}p\nCCOMPN voutn vss {cap}p\n.ends ota_stage1')
        name=f'{tag}_c{cap}';p=base/f'{name}.spi';p.write_text(text)
        try:
            m=r.ac_noise(dut=p,out=f'explore/{name}');m['candidate']=name;rows.append(m)
            print(json.dumps(m),flush=True)
        except Exception as e:print(name,str(e),flush=True)
(base/'compensation.json').write_text(json.dumps(rows,indent=2))
