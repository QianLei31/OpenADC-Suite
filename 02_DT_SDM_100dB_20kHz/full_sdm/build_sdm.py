"""Build a complete conventional-OTA, transistor-level 3rd-order SC SDM.

The DUT has only SKY130 MOS / MIM instances and resistors. Input, supply,
references, master clock and reset are external testbench ports. No behavioral
integrators, ideal quantizer, controlled source or ideal switch is in the DUT.
"""
from pathlib import Path
import math,re,json,hashlib,argparse
from scipy.io import loadmat
from dwa_cells import build_dwa

ROOT=Path(__file__).resolve().parent
PROJECT=ROOT.parent
REF=Path('E:/Qoder_proj/analog-design-bench/tasks')
PDK=Path('E:/Qoder_proj/sky130_pdk/sky130/continuous/sky130.lib.spice')
parts=[]

def emit(text=''):
    parts.append(text)

def mos(name,d,g,s,b,pol,w,l=.15):
    nf=max(1,round(w/8));ad=.29*w;pd=2*w+.58*nf
    return f'{name} {d} {g} {s} {b} sky130_fd_pr__{pol}fet_01v8 w={w:.10g} l={l:.10g} nf={nf} ad={ad:.10g} as={ad:.10g} pd={pd:.10g} ps={pd:.10g}'

def cap(name,p,n,value):
    count=max(1,math.ceil(value/.8e-12-1e-9));side=math.sqrt(value/count/2e-15)-.15
    assert side>=2,'MIM unit too small for this implementation'
    return '\n'.join(f'X{name}_{i} {p} {n} sky130_fd_pr__cap_mim_m3_1 w={side:.12g} l={side:.12g}' for i in range(count))

def logical():
    emit('.subckt inv a y vdd vss')
    emit(mos('XN','y','a','vss','vss','n',2));emit(mos('XP','y','a','vdd','vdd','p',4));emit('.ends inv')
    emit('.subckt invbuf a y vdd vss')
    emit(mos('XN','y','a','vss','vss','n',32));emit(mos('XP','y','a','vdd','vdd','p',64));emit('.ends invbuf')
    emit('.subckt buf a y vdd vss\nX1 a n vdd vss inv\nX2 n y vdd vss invbuf\n.ends buf')
    emit('.subckt nand2 a b y vdd vss')
    emit(mos('XP1','y','a','vdd','vdd','p',4));emit(mos('XP2','y','b','vdd','vdd','p',4))
    emit(mos('XN1','y','a','n','vss','n',4));emit(mos('XN2','n','b','vss','vss','n',4));emit('.ends nand2')
    emit('.subckt nor2 a b y vdd vss')
    emit(mos('XP1','n','a','vdd','vdd','p',8));emit(mos('XP2','y','b','n','vdd','p',8))
    emit(mos('XN1','y','a','vss','vss','n',2));emit(mos('XN2','y','b','vss','vss','n',2));emit('.ends nor2')
    emit('.subckt and2 a b y vdd vss\nX1 a b n vdd vss nand2\nX2 n y vdd vss inv\n.ends and2')
    emit('.subckt or2 a b y vdd vss\nX1 a b n vdd vss nor2\nX2 n y vdd vss inv\n.ends or2')
    emit('.subckt nand4 a b c d y vdd vss')
    for i,g in enumerate(['a','b','c','d']):emit(mos(f'XP{i}','y',g,'vdd','vdd','p',4))
    for i,g in enumerate(['a','b','c','d']):emit(mos(f'XN{i}','y' if i==0 else f'n{i}',g,'vss' if i==3 else f'n{i+1}','vss','n',8))
    emit('.ends nand4')
    emit('.subckt tg a b en enb vdd vss')
    emit(mos('XN','a','en','b','vss','n',16));emit(mos('XP','a','enb','b','vdd','p',32));emit('.ends tg')
    emit('.subckt tgsmall a b en enb vdd vss')
    emit(mos('XN','a','en','b','vss','n',4));emit(mos('XP','a','enb','b','vdd','p',8));emit('.ends tgsmall')

def delay(name,resistance):
    emit(f'.subckt {name} a y vdd vss\nRD a rc {resistance:g}')
    emit(cap('CD','rc','vss',.1e-12));emit('X1 rc n vdd vss inv\nX2 n y vdd vss invbuf')
    emit(f'.ends {name}')

def clocks(shift_phi2=True):
    delay('delay_sum',40e3);delay('delay_quant',80e3);delay('delay_phase',180e3)
    if shift_phi2:delay('delay_integrate',60e3)
    emit('.subckt phases vdd vss clk rst p1 p1b ps psb pq pqb p2 p2b p1l p1lb')
    emit('XR rst rstb vdd vss inv\nXC clk clkb vdd vss invbuf')
    emit('XD1 clk dclk vdd vss delay_phase\nXD2 clkb dclkb vdd vss delay_phase')
    emit('XDS clkb ds vdd vss delay_sum\nXDQ clkb dq vdd vss delay_quant')
    for label,a,b in [('1','clk','dclk'),('2','clkb','dclkb'),('s','clkb','ds'),('q','clkb','dq')]:
        emit(f'XA{label} {a} {b} pre{label} vdd vss and2\nXG{label} pre{label} rstb raw{label} vdd vss and2')
        source=f'raw{label}'
        if label=='2' and shift_phi2:
            emit('XSHIFT raw2 shifted2 vdd vss delay_integrate')
            source='shifted2'
        emit(f'XB{label} {source} p{label} vdd vss buf\nXI{label} p{label} p{label}b vdd vss invbuf')
    # Late sampling controls ensure the capacitor's reference plate opens first.
    emit('XL1 p1 nlate vdd vss invbuf\nXL2 nlate p1l vdd vss invbuf\nXL3 p1l p1lb vdd vss invbuf')
    emit('.ends phases')

def otas(iref1,input_scale1,load_scale1):
    original=(REF/'sky130-telescopic-cascode-ota-pvt-fix/solution/circuit.spi').read_text()
    configs=[('ota1',iref1,input_scale1,load_scale1),('ota2',3,1,1),('ota3',1.5,1,1)]
    for name,current,input_scale,load_scale in configs:
        text=original.replace('telescopic_cascode_ota',name)
        lines=[]
        for line in text.splitlines():
            tok=line.split();inst=tok[0] if tok else ''
            if inst in ['XINP','XINN','XR1']:
                line=re.sub(r'\bl=([\d.]+)',lambda m:f'l={float(m[1])*input_scale:.10g}',line)
                line=re.sub(r'\bw=([\d.]+)',lambda m:f'w={float(m[1])*input_scale:.10g}',line)
                line=re.sub(r'\bnf=(\d+)',lambda m:f'nf={int(m[1])*input_scale}',line)
            if inst in ['XPTN','XPTP','XCML','XCMLO']:
                line=re.sub(r'\bl=([\d.]+)',lambda m:f'l={float(m[1])*load_scale:.10g}',line)
                line=re.sub(r'\bw=([\d.]+)',lambda m:f'w={float(m[1])*load_scale:.10g}',line)
                line=re.sub(r'\bnf=(\d+)',lambda m:f'nf={int(m[1])*load_scale}',line)
            if inst=='R1':line=f'R1 x1 srep {20e3*50/current:.10g}'
            if inst=='RB2':line=f'RB2 vdd x2 {24e3*50/current:.10g}'
            if line.startswith('X'):
                w=float(re.search(r'\bw=([\d.]+)',line)[1]);nf=int(re.search(r'\bnf=(\d+)',line)[1])
                line+=f' ad={.29*w:.10g} as={.29*w:.10g} pd={2*w+.58*nf:.10g} ps={2*w+.58*nf:.10g}'
            if line.startswith('C'):
                tokens=line.split();v=float(tokens[3][:-1])*{'f':1e-15,'p':1e-12}[tokens[3][-1]]
                line=cap(inst,tokens[1],tokens[2],v)
            lines.append(line)
        emit(f'* Conventional symmetric input OTA, reference current {current:g} uA.')
        emit('\n'.join(lines))

def bootstrap(off_clamp_scale=2):
    source=(REF/'sky130-bootstrap-sampler-fft/solution/circuit.spi').read_text()
    for suffix,scale in [('',1),('2',16),('3',32)]:
        cell=source.split('.subckt bootstrap_gate_driver')[0]
        cell=cell.replace('bootstrap_track_hold_cell','bootstrap_cell'+suffix)
        cell=cell.replace('CBOOTSTRAP bootstrap_top bootstrap_bottom 950f',cap('BOOT','bootstrap_top','bootstrap_bottom',4e-12/scale))
        lines=[]
        for line in cell.splitlines():
            if line.startswith('X') and 'fet_' in line:
                w=float(re.search(r'\bw=([\d.]+)',line)[1])/scale
                if suffix and line.startswith('XBOOTSTRAP_OFF_CLAMP '):w*=off_clamp_scale
                nf=max(1,round(int(re.search(r'\bnf=(\d+)',line)[1])/scale))
                line=re.sub(r'\bw=[\d.]+',f'w={w:.10g}',line)
                line=re.sub(r'\bnf=\d+',f'nf={nf}',line)
                line+=f' ad={.29*w:.10g} as={.29*w:.10g} pd={2*w+.58*nf:.10g} ps={2*w+.58*nf:.10g}'
            lines.append(line)
        emit('\n'.join(lines))
        emit(f'.subckt boot_switch{suffix} vdd vss enb vin vout')
        emit(f'XDRV vdd vss enb vin gb bootstrap_cell{suffix}')
        emit(mos('XSAMPLE','vout','gb','vin','vss','n',128/scale))
        emit(f'.ends boot_switch{suffix}')

def quantizer(G,scale=8,tail_strength=1.5):
    emit('.subckt cmp4 clk sp sn rp rn op on vdd vss')
    emit(mos('XTAIL','tail','clk','vss','vss','n',.5,.25*scale/tail_strength))
    for name,d,g in [('XIP','dx','sp'),('XIN','dy','sn'),('XRP','dy','rp'),('XRN','dx','rn')]:
        emit(mos(name,d,g,'tail','vss','n',8/scale,.18))
    emit(mos('XNL1','on','op','dx','vss','n',8/scale));emit(mos('XNL2','op','on','dy','vss','n',8/scale))
    emit(mos('XPL1','on','op','vdd','vdd','p',8/scale));emit(mos('XPL2','op','on','vdd','vdd','p',8/scale))
    for name,node in [('XPC1','on'),('XPC2','op'),('XPC3','dx'),('XPC4','dy')]:emit(mos(name,node,'clk','vdd','vdd','p',8/scale))
    emit(cap('OPLOAD','op','vss',.1e-12/scale));emit(cap('ONLOAD','on','vss',.1e-12/scale))
    emit('.ends cmp4')
    emit('.subckt srlatch sn rn q qb vdd vss\nX1 sn qb q vdd vss nand2\nX2 rn q qb vdd vss nand2\n.ends srlatch')
    pins=' '.join(f'q{j} qb{j}' for j in range(1,8))
    emit(f'.subckt quant3 vdd vss vp vn vcm clk rst sp sn {pins} b2 b1 b0')
    emit('XR rst rstb vdd vss inv')
    runit=2e3;rend=(7*G-8)/2*runit
    emit(f'RENDL vn t0 {rend:.12g}\nRENDU t8 vp {rend:.12g}')
    for j in range(1,9):emit(f'RL{j} t{j-1} t{j} {runit:g}')
    for j in range(9):emit(cap(f'REF{j}',f't{j}','vcm',2e-12))
    for j in range(1,8):
        emit(f'XC{j} clk sp sn t{j} t{8-j} cp{j} cn{j} vdd vss cmp4')
        if j<=3:
            emit(f'XS{j} cn{j} rstb set{j} vdd vss and2\nXR{j} cp{j} rst reset{j} vdd vss or2')
        else:
            emit(f'XS{j} cn{j} rst set{j} vdd vss or2\nXR{j} cp{j} rstb reset{j} vdd vss and2')
        emit(f'XH{j} set{j} reset{j} q{j} qb{j} vdd vss srlatch')
    emit('XE1 q2 n2 vdd vss inv\nXE2 q4 n4 vdd vss inv\nXE3 q6 n6 vdd vss inv\nXE4 q7 n7 vdd vss inv')
    emit('XE5 q2 n4 x1 vdd vss nand2\nXE6 n6 x1 b1 vdd vss nand2')
    emit('XE7 q5 n6 y1 vdd vss nand2\nXE8 q3 n4 y2 vdd vss nand2\nXE9 q1 n2 y3 vdd vss nand2')
    emit('XE10 n7 y1 y2 y3 b0 vdd vss nand4\nXE11 q4 b2 vdd vss buf\n.ends quant3')

def sc_cells(coeff,ci_factors):
    # Reset top plates first, sample signal on late phase; all MOS switches.
    emit('.subckt int1 vdd vss vcm vp vn ip im iref p1 p1b p1l p1lb p2 p2b rst rstb '+
         ' '.join(f'q{j} qb{j}' for j in range(1,8))+' op on')
    emit('XA vss iref vdd an ap vcm on op ota1')
    emit(cap('CI1P','on','ap',40e-12*ci_factors[0]));emit(cap('CI1N','op','an',40e-12*ci_factors[0]))
    emit('XRP on ap rst rstb vdd vss tg\nXRN op an rst rstb vdd vss tg')
    emit('XBS1 vdd vss p1lb im samplep boot_switch\nXBS2 vdd vss p1lb ip samplen boot_switch')
    emit('XRESET p1 rst reset vdd vss or2\nXRESETB reset resetb vdd vss invbuf')
    emit('XTP sp vcm reset resetb vdd vss tg\nXTN sn vcm reset resetb vdd vss tg')
    emit('XIP sp ap p2 p2b vdd vss tg\nXIN sn an p2 p2b vdd vss tg')
    for j in range(1,8):
        emit(cap(f'CS1P{j}','sp',f'bp{j}',20e-12/7));emit(cap(f'CS1N{j}','sn',f'bn{j}',20e-12/7))
        emit(f'XSP{j} bp{j} samplep p1l p1lb vdd vss tg\nXSN{j} bn{j} samplen p1l p1lb vdd vss tg')
        emit(f'XBRP{j} bp{j} vcm rst rstb vdd vss tg\nXBRN{j} bn{j} vcm rst rstb vdd vss tg')
        emit(f'XDP{j} p2 q{j} e{j} vdd vss and2\nXDN{j} p2 qb{j} eb{j} vdd vss and2')
        emit(f'XEPI{j} e{j} ei{j} vdd vss invbuf\nXENI{j} eb{j} ebi{j} vdd vss invbuf')
        emit(f'XVP{j} bp{j} vn e{j} ei{j} vdd vss tg\nXVN{j} bp{j} vp eb{j} ebi{j} vdd vss tg')
        emit(f'XNP{j} bn{j} vp e{j} ei{j} vdd vss tg\nXNN{j} bn{j} vn eb{j} ebi{j} vdd vss tg')
    emit('.ends int1')
    for stage,cs,gain in [(2,2e-12,coeff[1]),(3,.5e-12,coeff[2])]:
        emit(f'.subckt int{stage} vdd vss vcm ip im iref p1 p1b p1l p1lb p2 p2b rst rstb op on')
        emit(f'XA vss iref vdd an ap vcm on op ota{stage}')
        emit(cap('CIP','on','ap',cs/gain*ci_factors[stage-1]));emit(cap('CIN','op','an',cs/gain*ci_factors[stage-1]))
        emit('XRP on ap rst rstb vdd vss tg\nXRN op an rst rstb vdd vss tg')
        emit('XRESET p1 rst reset vdd vss or2\nXRESETB reset resetb vdd vss invbuf')
        emit('XTP sp vcm reset resetb vdd vss tg\nXTN sn vcm reset resetb vdd vss tg')
        emit(f'XBS1 vdd vss p1lb im bp boot_switch{stage}\nXBS2 vdd vss p1lb ip bn boot_switch{stage}')
        emit(cap('CSP','sp','bp',cs));emit(cap('CSN','sn','bn',cs))
        emit('XIP sp ap p2 p2b vdd vss tg\nXIN sn an p2 p2b vdd vss tg')
        emit('XBP bp vcm p2 p2b vdd vss tg\nXBN bn vcm p2 p2b vdd vss tg')
        emit('XBRP bp vcm rst rstb vdd vss tg\nXBRN bn vcm rst rstb vdd vss tg')
        emit(f'.ends int{stage}')

def summation(weights,small_clamp=True):
    G=sum(weights);unit=2e-12/G
    emit('.subckt csum vdd vss vcm ip im x1p x1n x2p x2n x3p x3n p1 p1b p1l p1lb ps psb rst rstb sp sn')
    emit('XR p1 rst reset vdd vss or2\nXRB reset resetb vdd vss invbuf')
    clamp='tgsmall' if small_clamp else 'tg'
    emit(f'XRP sp vcm reset resetb vdd vss {clamp}\nXRN sn vcm reset resetb vdd vss {clamp}')
    for j,(vp,vn,w) in enumerate(zip(['ip','x1p','x2p','x3p'],['im','x1n','x2n','x3n'],weights)):
        emit(cap(f'SP{j}','sp',f'bp{j}',unit*w));emit(cap(f'SN{j}','sn',f'bn{j}',unit*w))
        emit(f'XIP{j} bp{j} {vn} p1l p1lb vdd vss tgsmall\nXIN{j} bn{j} {vp} p1l p1lb vdd vss tgsmall')
        emit(f'XCP{j} bp{j} vcm ps psb vdd vss tgsmall\nXCN{j} bn{j} vcm ps psb vdd vss tgsmall')
        emit(f'XRBP{j} bp{j} vcm rst rstb vdd vss tgsmall\nXRBN{j} bn{j} vcm rst rstb vdd vss tgsmall')
    emit('.ends csum')

def build(iref1=35,input_scale1=12,load_scale1=7,quant_scale=8,small_clamp=True,
          ci_factors=(.91445,.9014,.9564),off_clamp_scale=2,tail_strength=1.5,shift_phi2=True):
    parts.clear()
    ROOT.mkdir(parents=True,exist_ok=True)
    saved=loadmat(PROJECT/'matlab/results/lowpower/lowpower_model.mat',squeeze_me=True,struct_as_record=False)['r']
    M=saved.ABCD;coeff=[M[0,3],M[1,0],M[2,1]];weights=[1,*M[3,:3]];G=sum(weights)
    emit('* Complete conventional-OTA third-order, 3-bit, fully differential SC SDM.')
    emit('* SKY130 continuous PDK. All active DUT blocks are MOS circuits.')
    emit('* Reused reference OTA/bootstrap/comparator ideas: see provenance.json.')
    logical();build_dwa(emit,mos);clocks(shift_phi2);otas(iref1,input_scale1,load_scale1);bootstrap(off_clamp_scale);quantizer(G,quant_scale,tail_strength);sc_cells(coeff,ci_factors);summation(weights,small_clamp)
    emit('.subckt sdm3 vdd vss vcm vp vn vip vin iref1 iref2 iref3 clk rst b2 b1 b0 '+
         ' '.join(f'q{j}' for j in range(1,8))+' x1p x1n x2p x2n x3p x3n')
    emit('XR rst rstb vdd vss invbuf\nXCLK vdd vss clk rst p1 p1b ps psb pq pqb p2 p2b p1l p1lb phases')
    qp=' '.join(f'q{j} qb{j}' for j in range(1,8))
    dp=' '.join(f'd{j} db{j}' for j in range(1,8))
    qi=' '.join(f'q{j}' for j in range(1,8))
    emit(f'XDWA vdd vss p1 p1b rst b2 b1 b0 {qi} {dp} dwa7')
    emit(f'XI1 vdd vss vcm vp vn vip vin iref1 p1 p1b p1l p1lb p2 p2b rst rstb {dp} x1p x1n int1')
    emit('XI2 vdd vss vcm x1p x1n iref2 p1 p1b p1l p1lb p2 p2b rst rstb x2p x2n int2')
    emit('XI3 vdd vss vcm x2p x2n iref3 p1 p1b p1l p1lb p2 p2b rst rstb x3p x3n int3')
    emit('XSUM vdd vss vcm vip vin x1p x1n x2p x2n x3p x3n p1 p1b p1l p1lb ps psb rst rstb sum_p sum_n csum')
    emit(f'XQ vdd vss vp vn vcm pq rst sum_p sum_n {qp} b2 b1 b0 quant3')
    emit('.ends sdm3')
    netlist=ROOT/'sdm3.spi';netlist.write_text('\n'.join(parts)+'\n',encoding='ascii')
    config={'order':3,'quantizer_bits':3,'fs_Hz':5.12e6,'BW_Hz':20e3,'VDD_V':1.8,'VCM_V':.9,
       'VREFP_V':1.3,'VREFN_V':.5,'IREF_uA':[iref1,3,1.5],'integrator_coefficients':coeff,
       'ota1_input_geometry_scale':input_scale1,'ota1_load_geometry_scale':load_scale1,
       'quantizer_geometry_scale_down':quant_scale,'sum_small_clamp':small_clamp,
       'quantizer_tail_strength':tail_strength,
       'quantizer_tail_dimensions_um':[.5,.25*quant_scale/tail_strength],
       'integration_phase_shifted':shift_phi2,
       'integration_phase_delay_R_ohm':60000 if shift_phi2 else 0,
       'integrator_capacitances_pF':{'Cs':[20,2,.5],'Ci':[40*ci_factors[0],2/coeff[1]*ci_factors[1],.5/coeff[2]*ci_factors[2]]},
       'ci_settling_compensation_factors':list(ci_factors),'bootstrap_later_off_clamp_scale':off_clamp_scale,
       'feedforward_weights':weights,'passive_sum_divisor':G,'input_peak_V':.4,
       'target_SNDR_dB':100,'status':'complete transistor netlist generated; performance not yet verified',
       'DWA_implemented':True,'netlist_sha256':hashlib.sha256(netlist.read_bytes()).hexdigest()}
    (ROOT/'config.json').write_text(json.dumps(config,indent=2))
    provenance={'pdk':str(PDK),'reference_repository':'E:/Qoder_proj/analog-design-bench',
        'reference_tasks':['sky130-telescopic-cascode-ota-pvt-fix','sky130-bootstrap-sampler-fft','sky130-flash-adc-3bit-pvt'],
        'reference_content_license':'CC BY-NC 4.0; original repository LICENSES applies',
        'not_used':['multitanh input stage','56 pF input shunt workaround','behavioral integrators','ideal DUT quantizer','ideal DUT switches']}
    (ROOT/'provenance.json').write_text(json.dumps(provenance,indent=2));print(json.dumps(config,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--iref1',type=float,default=35)
    parser.add_argument('--input-scale',type=int,default=12)
    parser.add_argument('--load-scale',type=int,default=7)
    parser.add_argument('--quant-scale',type=int,default=8)
    parser.add_argument('--ci-factors',type=float,nargs=3,default=[.91445,.9014,.9564])
    parser.add_argument('--off-clamp-scale',type=float,default=2)
    parser.add_argument('--tail-strength',type=float,default=1.5)
    parser.add_argument('--unshifted-phi2',action='store_true')
    parser.add_argument('--large-sum-clamp',action='store_true')
    parser.add_argument('--output-directory',type=Path)
    args=parser.parse_args()
    if args.output_directory:ROOT=args.output_directory.resolve()
    build(args.iref1,args.input_scale,args.load_scale,args.quant_scale,not args.large_sum_clamp,args.ci_factors,args.off_clamp_scale,args.tail_strength,not args.unshifted_phi2)
