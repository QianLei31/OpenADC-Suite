from pathlib import Path
import tarfile,json
import numpy as np
from scipy.interpolate import CubicSpline
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
here=Path(__file__).resolve().parent;out=here/'gmr_load';out.mkdir(exist_ok=True)
with tarfile.open(here/'gmr_load_results.tar.gz') as tar:
 for m in tar.getmembers():assert (out/m.name).resolve().is_relative_to(out.resolve()) and (m.isfile() or m.isdir())
 tar.extractall(out)
meta=json.loads((out/'summary.json').read_text());R=meta['R_ohm_each']
old_single=json.loads((here/'single_mos/analysis.json').read_text());old_diff=json.loads((here/'diff_pair/analysis.json').read_text())
sd=np.genfromtxt(out/'single_dc.csv',delimiter=',',names=True);dd=np.genfromtxt(out/'diff_dc.csv',delimiter=',',names=True)
si=CubicSpline(sd['vgs_V'],sd['vout_V']);di=CubicSpline(dd['vid_V'],dd['vod_V'])
q=np.argmin(abs(sd['vgs_V']-.7));qd=np.argmin(abs(dd['vid_V']));gm=sd['gm_S'][q];gds=sd['gds_S'][q]
summary={'R_ohm':R,'single_quiescent_output_V':float(si(.7)),'diff_quiescent_outputs_V':[float(dd['vop_V'][qd]),float(dd['von_V'][qd])],
 'single_gain_from_DC_derivative':float(si(.7,1)),'diff_gain_from_DC_derivative':float(di(0,1)),
 'gm_R_using_intrinsic_gm':float(-gm*R),'gm_R_using_terminal_gm':float(-old_single['bias_terminal_gm_uS']*1e-6*R),
 'gm_divide_Gplusgds_using_intrinsic_parameters':float(-gm/(1/R+gds)),
 'intrinsic_gm_uS':float(gm*1e6),'intrinsic_gds_uS':float(gds*1e6),'intrinsic_ro_kohm':float(1/gds/1e3),'comparisons':[]}
traces={}
for kind,amps in [('single',[10,50]),('diff',[10,20,50,100])]:
 for amp in amps:
  td=np.genfromtxt(out/('%s_tran_%dmV.csv'%(kind,amp)),delimiter=',',names=True);traces[kind,amp]=td
  sel=(td['time_s']>=.001-1e-12)&(td['time_s']<.005-1e-12);y=td['vout_V' if kind=='single' else 'vod_V'][sel];assert len(y)==4000
  z=np.fft.rfft(y-np.mean(y));a=2*abs(z)/len(y);k=4;harm=np.array([a[j*k] for j in range(2,11)])
  old=(old_single if kind=='single' else old_diff)['transient_1kHz'][str(amp)]
  if kind=='single':mask=abs(sd['vgs_V']-.7)<=amp/1000+1e-10;margin=sd['vds_intrinsic_V'][mask]-sd['vdsat_V'][mask];drmin=float(min(y));drmax=float(max(y))
  else:mask=abs(dd['vid_V'])<=amp/1000+1e-10;margin=np.r_[dd['vds_p_intrinsic_V'][mask]-dd['vdsat_p_V'][mask],dd['vds_n_intrinsic_V'][mask]-dd['vdsat_n_V'][mask]];drmin=float(min(np.r_[td['vop_V'][sel],td['von_V'][sel]]));drmax=float(max(np.r_[td['vop_V'][sel],td['von_V'][sel]]))
  summary['comparisons'].append({'topology':kind,'input_peak_mV':amp,'per_gate_peak_mV':amp if kind=='single' else amp/2,
   'clamped_THD_percent':old['THD_2_to_10_percent'],'loaded_THD_percent':float(np.linalg.norm(harm)/a[k]*100),
   'clamped_HD2_dBc':old['HD2_dBc'],'loaded_HD2_dBc':float(20*np.log10(a[2*k]/a[k])),
   'clamped_HD3_dBc':old['HD3_dBc'],'loaded_HD3_dBc':float(20*np.log10(a[3*k]/a[k])),
   'output_fundamental_peak_V':float(a[k]),'output_fundamental_gain':float(a[k]/(amp/1000)),
   'output_DC_V':float(np.mean(y)),'single_ended_drain_range_V':[drmin,drmax],'minimum_DC_saturation_margin_V':float(min(margin))})
  theta=2*np.pi*4*np.arange(4000)/4000
  quasi=si(.7+amp/1000*np.sin(theta)) if kind=='single' else di(amp/1000*np.sin(theta))
  qa=2*abs(np.fft.rfft(quasi-np.mean(quasi)))/len(quasi)
  summary['comparisons'][-1]['DC_predicted_HD3_dBc']=float(20*np.log10(qa[3*k]/qa[k]))
  summary['comparisons'][-1]['tran_minus_DC_HD3_dB']=summary['comparisons'][-1]['loaded_HD3_dBc']-summary['comparisons'][-1]['DC_predicted_HD3_dBc']
(out/'analysis.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axs=plt.subplots(2,2,figsize=(11,7),layout='constrained');blue='#087C9D';orange='#C66338'
os=np.genfromtxt(here/'single_mos/dc.csv',delimiter=',',names=True);oi=CubicSpline(os['vgs_V'],os['id_A']);v=np.linspace(.65,.75,1001)
axs[0,0].plot((v-.7)*1000,1.8-R*oi(v),ls='--',color=orange,label='Fixed-drain current mapped through R');axs[0,0].plot((v-.7)*1000,si(v),color=blue,lw=2,label='Actual resistor-loaded MOS');axs[0,0].set(xlabel='Single-ended input change (mV)',ylabel='Output voltage (V)',title='a  Single-ended DC transfer');axs[0,0].legend(fontsize=8)
od=np.genfromtxt(here/'diff_pair/dc.csv',delimiter=',',names=True);oi=CubicSpline(od['vid_V'],od['idiff_A']);v=np.linspace(-.1,.1,1001)
axs[0,1].plot(v*1000,-R*oi(v),ls='--',color=orange,label='Fixed-drain current mapped through R');axs[0,1].plot(v*1000,di(v),color=blue,lw=2,label='Actual resistor-loaded pair');axs[0,1].set(xlabel='Differential input (mV)',ylabel='Differential output (V)',title='b  Differential DC transfer');axs[0,1].legend(fontsize=8)
v=np.linspace(-.05,.05,1001);axs[1,0].plot(v*1000,-R*CubicSpline(os['vgs_V'],os['id_A'])(.7+v,1),ls='--',color=orange,label='Frozen-drain reference');axs[1,0].plot(v*1000,si(.7+v,1),color=blue,lw=2,label='Resistor-loaded');axs[1,0].set(xlabel='Single-ended input change (mV)',ylabel='Local voltage gain (V/V)',title='c  Local gain varies despite constant R');axs[1,0].legend(fontsize=8)
rows=[r for r in summary['comparisons'] if r['topology']=='diff'];amps=[r['input_peak_mV'] for r in rows]
axs[1,1].plot(amps,[r['clamped_HD3_dBc'] for r in rows],'o--',color=orange,label='Fixed-drain pair');axs[1,1].plot(amps,[r['loaded_HD3_dBc'] for r in rows],'o-',color=blue,label='Resistor-loaded pair');axs[1,1].set(xlabel='Differential input peak (mV)',ylabel='HD3 (dBc)',title='d  1-kHz differential distortion');axs[1,1].legend(fontsize=8)
for ax in axs.flat:ax.grid(alpha=.18);ax.set_axisbelow(True)
fig.suptitle('Ideal resistor load: R = %.3f kohm | same NMOS, same quiescent bias | TT, 27 C'%(R/1e3),fontsize=13)
fig.savefig(out/'gmr_load_comparison.png',dpi=170);fig.savefig(out/'gmr_load_comparison.svg');plt.close(fig)
