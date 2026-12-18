from pathlib import Path
import tarfile,json
import numpy as np
from scipy.interpolate import CubicSpline
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
here=Path(__file__).resolve().parent;out=here/'single_mos';out.mkdir(exist_ok=True)
with tarfile.open(here/'single_mos_gm_results.tar.gz') as tar:
 for m in tar.getmembers():
  assert (out/m.name).resolve().is_relative_to(out.resolve())
  assert m.isfile() or m.isdir()
 tar.extractall(out)
for deck in out.glob('*/input.scs'):
 deck.write_text(deck.read_text().replace('include "models.scs"','include "../models.scs"'))
d=np.genfromtxt(out/'dc.csv',delimiter=',',names=True);v=d['vgs_V'];iv=CubicSpline(v,d['id_A']);gm=CubicSpline(v,d['intrinsic_gm_S']);v0=.7;i0=float(iv(v0));g0=float(gm(v0));gterm=float(iv(v0,1))
samples=[]
for x in [.65,.69,.7,.71,.75]:samples.append({'VGS_V':x,'ID_uA':float(iv(x)*1e6),'gm_uS':float(gm(x)*1e6),'gm_change_percent':float((gm(x)/g0-1)*100)})
local=abs(v-v0)<=.0200001
c=np.polynomial.polynomial.polyfit((v[local]-v0)/.02,d['id_A'][local]-i0,5)
derivatives={'gm_terminal_S':float(c[1]/.02),'dgm_dVGS_A_per_V2':float(2*c[2]/.02**2),'d2gm_dVGS2_A_per_V3':float(6*c[3]/.02**3)}
harmonics={};traces={}
for amp in [10,50]:
 td=np.genfromtxt(out/('tran_%dmV.csv'%amp),delimiter=',',names=True)
 # Four exact coherent 1-kHz periods, with final duplicate endpoint excluded.
 sel=(td['time_s']>=.001-1e-12)&(td['time_s']<.005-1e-12);t=td['time_s'][sel];y=td['id_A'][sel];assert len(t)==4000,len(t)
 z=np.fft.rfft(y-np.mean(y));a=2*abs(z)/len(y);k=4;hs=np.array([a[j*k] for j in range(2,11)])
 harmonics[str(amp)]={'input_peak_mV':amp,'fundamental_current_peak_uA':float(a[k]*1e6),'HD2_dBc':float(20*np.log10(a[2*k]/a[k])),'HD3_dBc':float(20*np.log10(a[3*k]/a[k])),'THD_2_to_10_percent':float(np.linalg.norm(hs)/a[k]*100),'THD_2_to_10_dB':float(20*np.log10(np.linalg.norm(hs)/a[k]))}
 traces[amp]=td
summary={'single_device':'SKY130 nfet_01v8, W=2 um, L=0.15 um, nf=1, TT, 27 C','VDS_V':.9,'VBS_V':0,'bias_VGS_V':v0,'bias_ID_uA':i0*1e6,'bias_model_gm_uS':g0*1e6,'bias_terminal_gm_uS':gterm*1e6,'device_model_vs_terminal_gm_difference_percent':(g0/gterm-1)*100,'maximum_vdsat_over_sweep_V':float(max(d['vdsat_V'])),'samples':samples,'local_Id_derivatives':derivatives,'transient_1kHz':harmonics,'noise_enabled':False}
(out/'analysis.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
fig,axs=plt.subplots(2,2,figsize=(11,7),layout='constrained')
axs[0,0].plot(v,d['id_A']*1e6,color='#087C9D',lw=2);axs[0,0].set(xlabel='$V_{GS}$ (V)',ylabel='$I_D$ (uA)',title='a  Single-NMOS DC transfer')
axs[0,0].plot(v0,i0*1e6,'o',color='#B9542C');axs[0,0].annotate('Bias: %.2f V, %.2f uA'%(v0,i0*1e6),(v0,i0*1e6),xytext=(.2,.68),textcoords='axes fraction',arrowprops={'arrowstyle':'->','color':'#777777'})
axs[0,1].plot(v,d['intrinsic_gm_S']*1e6,color='#087C9D',lw=2,label='Spectre device $g_m$');axs[0,1].plot(v,d['terminal_gm_S']*1e6,ls='--',color='#C66338',lw=1,label='$dI_D/dV_{GS}$ (terminal)');axs[0,1].plot(v0,g0*1e6,'o',color='#B9542C');axs[0,1].set(xlabel='$V_{GS}$ (V)',ylabel='$g_m$ (uS)',title='b  Transconductance is bias-dependent');axs[0,1].legend(fontsize=8)
z=np.linspace(-.05,.05,1001);delta=(gm(v0+z)/g0-1)*100
axs[1,0].plot(z*1e3,delta,color='#087C9D',lw=2);axs[1,0].axhline(0,color='#777777',ls='--',lw=.8);axs[1,0].axvline(0,color='#777777',ls='--',lw=.8);axs[1,0].set(xlabel='$v_{gs}$ about 0.7-V bias (mV)',ylabel='$g_m/g_{m0}-1$ (%)',title='c  Local gain variation')
for x in [-50,-10,10,50]:axs[1,0].plot(x,(gm(v0+x/1000)/g0-1)*100,'o',color='#B9542C',ms=4)
td=traces[50];sel=(td['time_s']>=.003)&(td['time_s']<=.004)
actual=(td['id_A'][sel]-i0)*1e6;linear=gterm*(td['vgs_V'][sel]-v0)*1e6
axs[1,1].plot(td['time_s'][sel]*1e3,actual,color='#087C9D',lw=2,label='Spectre $I_D-I_{D0}$');axs[1,1].plot(td['time_s'][sel]*1e3,linear,color='#C66338',ls='--',lw=1.5,label='Constant-$g_m$ approximation');axs[1,1].set(xlabel='Time (ms)',ylabel='Drain-current change (uA)',title='d  1-kHz sine, 50-mV peak');axs[1,1].legend(fontsize=8)
for ax in axs.flat:ax.grid(alpha=.18);ax.set_axisbelow(True)
fig.suptitle('One SKY130 NMOS | W/L = 2/0.15 um | $V_{DS}$ = 0.9 V, $V_{BS}$ = 0 | TT, 27 C',fontsize=13)
fig.savefig(out/'single_mos_gm.png',dpi=170);fig.savefig(out/'single_mos_gm.svg');plt.close(fig)
