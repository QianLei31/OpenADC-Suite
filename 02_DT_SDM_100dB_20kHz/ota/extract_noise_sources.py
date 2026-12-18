"""Separate actual ngspice MOS/resistor flicker from remaining OTA noise.

This extracts a stationary, nominal-bias input-equivalent spectrum. It is not
PSS/PNoise and is explicitly an input-equivalent approximation for SC use.
"""
import json
import numpy as np
import run_ota as r

path=r.ROOT/'results/ac_tt_1.80_+27/bench.spi'
deck=path.read_text()
deck=deck.replace('noise v(outp,outn) VDIFF dec 100 1 1G',
                  'noise v(outp,outn) VDIFF dec 100 1 10G 1')
deck=deck.replace('wrdata noise.dat onoise_spectrum inoise_spectrum',
                  'wrdata all_noise.dat all')
folder,_,_=r.run_deck('pdkspectrum',deck,out='results/sampled_noise')
datafile=folder/'all_noise.dat'
names=datafile.open().readline().split()
data=np.loadtxt(datafile,skiprows=1)
freq=data[:,0]
onoise=data[:,names.index('onoise_spectrum')]
inoise=data[:,names.index('inoise_spectrum')]
flicker_indices=[j for j,n in enumerate(names) if n.endswith('1overf')]
flicker_out=np.sum(data[:,flicker_indices]**2,axis=1)
total_out=onoise**2
assert np.max(flicker_out/(total_out+1e-300))<1.000001
to_input=(inoise/onoise)**2
flicker=flicker_out*to_input
other=np.maximum(total_out-flicker_out,0)*to_input
np.savetxt(folder.parent/'ota_input_psd.csv',np.c_[freq,other,flicker,inoise**2],delimiter=',',
           header='frequency_Hz,nonflicker_input_V2_per_Hz,flicker_input_V2_per_Hz,total_input_V2_per_Hz',comments='')
indices=[j for j,n in enumerate(names) if n.startswith('onoise.m.') and n.count('.')==4]
at1k=np.argmin(abs(freq-1000))
ranking=sorted([{'name':names[j],'output_psd_fraction_at1k':float(data[at1k,j]**2/total_out[at1k])}
               for j in indices],key=lambda x:x['output_psd_fraction_at1k'],reverse=True)
summary={'flicker_source_count':len(flicker_indices),
         'flicker_fraction_at1k':float(flicker_out[at1k]/total_out[at1k]),
         'spectrum_end_Hz':float(freq[-1]),'ranked_device_totals':ranking[:12]}
(folder.parent/'source_breakdown.json').write_text(json.dumps(summary,indent=2))
print(json.dumps(summary,indent=2))
