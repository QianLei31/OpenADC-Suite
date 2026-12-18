from pathlib import Path

p = Path("run_ct_hybrid.py")
s = p.read_text()
old = """                 testbench='CT hybrid: SKY130 transistor OTA1 (ota1_ct v1) in int1, ideal int2/int3 OTAs, '
                           'ideal active summer (with its input-resistor load), ideal VA quantizer/NRZ DAC; '
                           'Spectre APS; chop=%s; noise=%s' % (a.chop, a.noise),"""
new = """                 testbench=tb_desc(a),"""
assert old in s
s = s.replace(old, new)
fn = '''

def tb_desc(a):
    """What is transistor-level and what is ideal, derived from the core netlist used."""
    core = Path(a.core).name
    if core.startswith('ct_full_core'):
        d = ('CT full: SKY130 transistor OTA1-CT v2 (chopped), OTA2, OTA3, summer OTA, 7 StrongARM comparators '
             '+ NAND SR latches with resistive level shift (ideal 0.4-2.3 uA shift currents), encoder, DWA, '
             '7 retiming DFFs, 14 unit drivers, integrator reset TGs; ideal: vp/vn references (1.3/0.5 V), VCM, '
             'OTA bias currents, clocks, input source, chopper clock')
    elif core.startswith('ct_hybrid2_core'):
        d = ('CT hybrid2: SKY130 transistor OTA1-CT v2 (chopped), OTA2, OTA3, summer OTA; '
             'ideal VA quantizer/NRZ DAC/ELD source')
    else:
        d = ('CT hybrid: SKY130 transistor OTA1 in int1, ideal int2/int3 OTAs, ideal active summer '
             '(with its input-resistor load), ideal VA quantizer/NRZ DAC')
    return d + '; core %s; Spectre APS profile %s; chop=%s; noise=%s' % (core, a.profile, a.chop, a.noise) + (
        ' (fmax %g Hz, fmin %g Hz, seed %d)' % (a.noisefmax, a.noisefmin, a.noiseseed) if a.noise else '')
'''
i = s.index("\ndef main(")
s = s[:i] + fn + s[i:]
p.write_text(s)
print("patched")
