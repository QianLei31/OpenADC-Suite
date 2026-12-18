from pathlib import Path
import tarfile,json
import numpy as np
from scipy.interpolate import CubicSpline
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
here=Path(__file__).resolve().parent;out=here/'diff_pair';out.mkdir(exist_ok=True)
with tarfile.open(here/'diff_pair_gm_results.tar.gz') as tar:
 for m in tar.getmembers():assert (out/m.name).resolve().is_relative_to(out.resolve()) and (m.isfile() or m.isdir())
 tar.extractall(out)
d=np.genfromtxt(out/'dc.csv',delimiter=',',names=True);v=d['vid_V'];iv=CubicSpline(v,d['idiff_A']);g0=float(iv(0,1));id0=float(iv(0))
limits=[]
for a in [.01,.02,.05,.1]:limits.append({'Vid_mV':1000*a,'Gm_uS':float(iv(a,1)*1e6),'Gm_change_percent':float((iv(a,1)/g0-1)*100),'dc_current_uA':float(iv(a)*1e6)})
local=abs(v)<=.02000001;c=np.polynomial.polynomial.polyfit(v[local]/.02,d['idiff_A'][local],5)
harmonics={};trace={}
for amp in [10,20,50,100]:
 td=np.genfromtxt(out/('tran_%dmV.csv'%amp),delimiter=',',names=True);trace[amp]=td;sel=(td['time_s']>=.001-1e-12)&(td['time_s']<.005-1e-12);y=td['idiff_A'][sel];assert len(y)==4000
 z=np.fft.rfft(y-np.mean(y));a=2*abs(z)/len(y);k=4;h=np.array([a[j*k] for j in range(2,11)])
 harmonics[str(amp)]={'differential_input_peak_mV':amp,'per_gate_input_peak_mV':amp/2,'fundamental_current_peak_uA':float(a[k]*1e6),'HD2_dBc':float(20*np.log10(a[2*k]/a[k])),'HD3_dBc':float(20*np.log10(a[3*k]/a[k])),'THD_2_to_10_percent':float(np.linalg.norm(h)/a[k]*100),'THD_2_to_10_dB':float(20*np.log10(np.linalg.norm(h)/a[k]))}
q=np.argmin(abs(v));meta=json.loads((out/'summary.json').read_text())
summary={'Gm0_uS':g0*1e6,'Idiff0_A':id0,'per_branch_bias_uA':[float(d['ip_A'][q]*1e6),float(d['in_A'][q]*1e6)],'tail_bias_V':float(d['tail_V'][q]),'maximum_current_sum_deviation_A':float(np.max(abs(d['ip_A']+d['in_A']-meta['tail_current_A']))),'odd_symmetry_max_residual_A':float(np.max(abs(iv(v)+iv(-v)))),'minimum_saturation_margin_V':float(np.min(.9-d['tail_V']-np.maximum(d['vdsat_p_V'],d['vdsat_n_V']))),'Gm_vs_Vid':limits,'local_polynomial_A_per_V_power':{str(j):float(c[j]/.02**j) for j in range(6)},'transient_1kHz':harmonics,'notes':'Fully matched, ideal tail, constant drains; tiny even harmonics are numerical residuals, not mismatch predictions.'}
(out/'analysis.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axs=plt.subplots(2,2,figsize=(11,7),layout='constrained');blue='#087C9D';orange='#C66338'
axs[0,0].plot(v*1000,d['ip_A']*1e6,color=blue,label='$I_{D+}$');axs[0,0].plot(v*1000,d['in_A']*1e6,color=orange,label='$I_{D-}$');axs[0,0].plot(v*1000,(d['ip_A']+d['in_A'])*1e6,color='#555555',ls='--',label='Sum = tail current');axs[0,0].set(xlabel='$v_{id}$ (mV)',ylabel='Branch current (uA)',title='a  Matched pair with ideal tail');axs[0,0].legend(fontsize=8)
axs[0,1].plot(v*1000,d['idiff_A']*1e6,color=blue,lw=2,label='Spectre $I_{D+}-I_{D-}$');axs[0,1].plot(v*1000,g0*v*1e6,color=orange,ls='--',label='$G_{m0}v_{id}$');axs[0,1].set(xlabel='$v_{id}$ (mV)',ylabel='Differential current (uA)',title='b  Odd transfer, with compression');axs[0,1].legend(fontsize=8)
mask=abs(v)<=.1000001;axs[1,0].plot(v[mask]*1000,(iv(v[mask],1)/g0-1)*100,color=blue,lw=2);axs[1,0].axhline(0,ls='--',lw=.8,color='#777777');axs[1,0].set(xlabel='$v_{id}$ (mV)',ylabel='$G_m/G_{m0}-1$ (%)',title='c  Differential transconductance still varies')
am=np.array([10,20,50,100]);h3=[harmonics[str(x)]['HD3_dBc'] for x in am];hd2=[harmonics[str(x)]['HD2_dBc'] for x in am]
axs[1,1].plot(am,h3,'o-',color=blue,label='HD3');axs[1,1].set(xlabel='Differential input peak (mV)',ylabel='HD3 / fundamental (dBc)',title='d  1-kHz transient: odd distortion remains');axs[1,1].text(.04,.92,'HD2 cancels to the numerical floor\n(ideal matching; no mismatch simulated)',transform=axs[1,1].transAxes,va='top',fontsize=9);axs[1,1].set_ylim(-73,-20)
for ax in axs.flat:ax.grid(alpha=.18);ax.set_axisbelow(True)
fig.suptitle('Two matched SKY130 NMOS | W/L = 2/0.15 um each | $I_{tail}$ = 14.90 uA',fontsize=13)
fig.savefig(out/'diff_pair_gm.png',dpi=170);fig.savefig(out/'diff_pair_gm.svg');plt.close(fig)
