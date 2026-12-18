"""Nominal terminal-voltage check of all three bootstrap sizes at input endpoints.
Reports observed voltages only; does not assert a foundry reliability rating.
"""
import re,json
import numpy as np
import run_sdm as r
r.DUT=r.ROOT/'sdm3_fast.spi'
source=(r.ROOT/'sdm3.spi').read_text();T=1/r.CFG['fs_Hz']
deck=r.head()+f'VEN enb 0 PULSE(1.8 0 20n 500p 500p {T/2:.12g} {T:.12g})\n'
expressions=[];labels=[]
for stage,suffix,cl in [(1,'',20),(2,'2',2),(3,'3',.5)]:
    block=re.search(r'(?ms)^\.subckt bootstrap_cell'+suffix+r' .*?^\.ends',source)[0]
    for j,vin in enumerate([.7,.9,1.1]):
        pre=f'xbs{stage}_{j}';inputnode=f'in{stage}_{j}';out=f'out{stage}_{j}'
        deck+=f'V{inputnode} {inputnode} 0 {vin}\nXBS{stage}_{j} vdd 0 enb {inputnode} {out} boot_switch{suffix}\nCH{stage}_{j} {out} vcm {cl}p\nRH{stage}_{j} {out} vcm 100G noisy=0\n'
        mapping={'vdd':'vdd','vss':'0','clk_inverted':'enb','vin':inputnode,'gate_boost':pre+'.gb'}
        devices=[('XSAMPLE',[out,pre+'.gb',inputnode,'0'])]
        for line in block.splitlines():
            t=line.split()
            if t and t[0].startswith('X') and len(t)>5 and 'fet_' in t[5]:
                nodes=[mapping.get(n,pre+'.xdrv.'+n) for n in t[1:5]]
                devices.append((t[0],nodes))
        for inst,(d,g,s,b) in devices:
            for terminal,a,z in [('VGS',g,s),('VGD',g,d),('VDS',d,s)]:
                expr=lambda n:'0' if n=='0' else f'v({n})'
                k=len(labels);expressions.append(f'let stress{k}={expr(a)}-{expr(z)}')
                labels.append({'stage':stage,'Vin_V':vin,'device':inst,'terminal':terminal})
deck+='.control\nset num_threads=1\nset wr_singlescale\nset wr_vecnames\nset numdgt=12\ntran 200p 1.8u 0 1n\n'
deck+='\n'.join(expressions)+'\nwrdata stress.dat '+' '.join(f'stress{k}' for k in range(len(labels)))+'\nquit\n.endc\n.end\n'
folder,_,secs=r.run('bootstrap_terminal_stress',deck,timeout=600)
d=np.loadtxt(folder/'stress.dat',skiprows=1);mask=d[:,0]>2*T
for k,row in enumerate(labels):row['max_abs_V']=float(np.max(abs(d[mask,k+1])))
result={'scope':'TT, 1.8V, 27C, input endpoints 0.7/0.9/1.1V, after first two clocks; no reliability pass/fail asserted',
 'worst_by_terminal':{key:max((x for x in labels if x['terminal']==key),key=lambda x:x['max_abs_V']) for key in ['VGS','VGD','VDS']},
 'all_terminal_maxima':labels,'elapsed_s':secs}
(folder/'metrics.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='all_terminal_maxima'},indent=2))
