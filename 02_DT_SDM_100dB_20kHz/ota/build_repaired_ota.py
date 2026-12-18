"""Build the accepted-topology candidate; still subject to verification.
Doublet input + long-channel tail mirrors + actual PDK MIM input capacitors.
"""
import re,math,json
import run_ota as r
source=(r.ROOT/'repair/mt_k4.45_c0.spi').read_text()
def build(area,linear_cap_pF=16):
    scale=math.sqrt(area);lines=[]
    for line in source.splitlines():
        name=line.split()[0] if line.split() else ''
        if name.startswith(('XILP','XILN','XIRP','XIRN')) or name=='XR1':
            t=line.split();w=float(re.search(r'\bw=([\d.]+)',line)[1])*scale
            l=float(re.search(r'\bl=([\d.]+)',line)[1])*scale
            count=math.ceil(w/700);w/=count;nf=max(1,round(w/12));ad=.29*w;pd=2*w+.58*nf
            for k in range(count):
                lines.append(f'{name}_A{k} '+ ' '.join(t[1:6])+f' l={l:.10g} w={w:.10g} nf={nf} ad={ad:.10g} as={ad:.10g} pd={pd:.10g} ps={pd:.10g}')
            continue
        if line.startswith('.ends'):
            count=round(linear_cap_pF/.8)
            lines += [f'* {count} parallel nominal 0.8 pF MIM cells = {linear_cap_pF:g} pF at each input.',
                    '* The selected continuous model uses W/L directly; no ignored mf multiplier.']
            for side,node in [('P','vinp'),('N','vinn')]:
                for k in range(count):lines.append(f'XCLIN{side}{k} {node} vss sky130_fd_pr__cap_mim_m3_1 w=19.85 l=19.85')
        if '50 uA into iref' in line:line='* 10 uA into iref; Cs=20p/side, Ci=40p/side, extra external Cp=4p/side.'
        lines.append(line)
    header=f'* Repaired low-power input stage, doublet W ratio=4.45, input gate area scale={area}.\n'
    suffix='' if linear_cap_pF==16 else f'_mim{linear_cap_pF:g}'
    p=r.ROOT/'repair'/f'ota_repaired_area{area}{suffix}.spi';p.write_text(header+'\n'.join(lines)+'\n');return p

if __name__=='__main__':
    r.CI=40e-12;r.CP=4e-12;r.CEFF=17e-12;r.BETA=.625
    for area in [1,2]:
        p=build(area)
        m=r.ac_noise(dut=p,out=f'repair/ota_repaired_area{area}',iref=10e-6)
        print(json.dumps({'area':area,**m}),flush=True)
