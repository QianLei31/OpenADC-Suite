#!/usr/bin/env python3
"""Exact selected-bin SKY130 Spectre model card for one MOS geometry.

Same two steps as the project's verified flow, applied to a single device:
  1. bin selection + geometry-local substitution: full_sdm/compile_models.py
     (latest matching .model in the family subckt wins; swx_* locals such as
     rsh are expanded with the instance geometry; name = shared_<k>_<sha14>);
  2. ngspice -> Spectre projection: convert_models.py (level/bin bounds
     dropped, expressions kept, AGAUSS -> 0, geometry to SI).

Geometry is given in the ngspice/sky130 scaled units (um, um^2), exactly as
compile_models.py reads it.

Usage: python make_bin_card.py n L W NF AD AS PD PS  -> writes cards/<name>.scs
       and cards/<name>.json (bin, geometry, instance parameter string).
"""
from pathlib import Path
import hashlib
import json
import re
import sys

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent
sys.path.insert(0, str(PROJ / 'typhoon_transfer/deploy/project/spectre/scripts'))
import convert_models as cm  # noqa: E402  (assignments, value, numeric, parameter_blocks)

MODELS = Path('E:/Qoder_proj/sky130_pdk/sky130/continuous/models_fet.spice')


def select_card(kind, geom):
    text = MODELS.read_text()
    family = 'sky130_fd_pr__%sfet_01v8' % kind
    block = re.search(r'(?ims)^\.subckt\s+' + family + r'\s.*?^\.ends[^\n]*', text).group()
    cards = re.findall(r'(?ims)^\.model\s+\S+\s+[np]mos.*?(?=^\.model|^\.ends)', block)
    active = '\n'.join(l for l in block.splitlines() if not l.lstrip().startswith('*'))
    delta = re.search(r'delvto\s*=\s*\{([^}]+)\}', active).group(1)
    local = {m[1]: m[2] for m in re.finditer(r'\b(swx_\w+)\s*=\s*\{([^}]+)\}', active)}

    values = {'l': 1, 'w': 1, 'nf': 1, 'ad': 0, 'as': 0, 'pd': 0, 'ps': 0,
              'sa': 0, 'sb': 0, 'sd': 0, 'mult': 1}
    values.update(geom)
    values.setdefault('nrd', .14 / values['w'])
    values.setdefault('nrs', .14 / values['w'])

    def in_range(x, lo, hi):
        return abs(x - lo) < 1e-9 or abs(x - hi) < 1e-9 or lo < x < hi

    chosen = []
    for card in cards:
        b = {k: float(v) for k, v in re.findall(r'\b(lmin|lmax|wmin|wmax)\s*=\s*([-+\d.eE]+)', card, re.I)}
        if in_range(values['l'] * 1e-6, b['lmin'], b['lmax']) and in_range(values['w'] * 1e-6, b['wmin'], b['wmax']):
            chosen.append((card, b))
    assert chosen, geom
    selected, bounds = chosen[-1]
    bin_name = re.search(r'\.model\s+(\S+)', selected, re.I)[1]

    def replace_expr(expr):
        for key, value in local.items():
            expr = re.sub(r'\b' + key + r'\b', '(' + value + ')', expr)
        for key, value in sorted(values.items(), key=lambda z: -len(z[0])):
            expr = re.sub(r'\b' + re.escape(key) + r'\b', '(%.15g)' % value, expr)
        return expr

    model_text = selected
    for key, value in local.items():
        model_text = re.sub(r'\b' + key + r'\b', '(' + replace_expr(value) + ')', model_text)
    assert not re.search(r'\bswx_\w+', model_text)
    name = 'shared_%s_%s' % (kind, hashlib.sha256(model_text.encode()).hexdigest()[:14])
    model_text = re.sub(r'(?i)\.model\s+\S+', '.model ' + name, model_text, count=1)
    return name, bin_name, bounds, model_text, replace_expr(delta), values


def to_spectre(model_text):
    header = None
    body = []
    for raw in model_text.splitlines():
        line = raw.strip()
        if not line or line.startswith('*'):
            continue
        if line.lower().startswith('.model'):
            t = line.split()
            header = (t[1], 'n' if t[2].lower() == 'nmos' else 'p')
        elif line.startswith('+'):
            body.append(line[1:])
    keep = [(k, v) for k, v in cm.assignments(' '.join(body))
            if k not in ['level', 'lmin', 'lmax', 'wmin', 'wmax']]
    text = ('model ' + header[0] + ' bsim4 type=' + header[1] + ' \\\n'
            + ' \\\n'.join('    ' + k + '=(' + v + ')' for k, v in keep))
    return text, keep


def instance_params(values, delta):
    pp = []
    for key in ['l', 'w', 'nf', 'ad', 'as', 'pd', 'ps', 'nrd', 'nrs', 'sa', 'sb', 'sd']:
        v = values[key]
        if key in ['l', 'w', 'pd', 'ps', 'sa', 'sb', 'sd']:
            v = v * 1e-6
        elif key in ['ad', 'as']:
            v = v * 1e-12
        pp.append('%s=(%.17g)' % (key, v))
    pp.append('delvto=(' + cm.value('{' + delta + '}') + ')')
    return ' '.join(pp)


def main():
    kind = sys.argv[1]
    keys = ['l', 'w', 'nf', 'ad', 'as', 'pd', 'ps']
    geom = {k: float(v) for k, v in zip(keys, sys.argv[2:9])}
    name, bin_name, bounds, model_text, delta, values = select_card(kind, geom)
    spectre, keep = to_spectre(model_text)
    out = HERE / 'cards'
    out.mkdir(exist_ok=True)
    with open(out / (name + '.scs'), 'w', encoding='ascii', newline='\n') as f:
        f.write('// %s selected bin %s for l=%g um w=%g um nf=%g (make_bin_card.py)\n%s\n'
                % (name, bin_name, geom['l'], geom['w'], geom['nf'], spectre))
    symbols = sorted({s for _, v in keep for s in re.findall(r'\b[a-z_]\w*\b', v)})
    meta = {'name': name, 'selected_bin': bin_name,
            'bin_bounds_um': {k: v * 1e6 for k, v in bounds.items()},
            'geometry_um': geom, 'instance_parameters': instance_params(values, delta),
            'symbols_used': symbols, 'models_fet_sha256': hashlib.sha256(MODELS.read_bytes()).hexdigest()}
    (out / (name + '.json')).write_text(json.dumps(meta, indent=2))
    print(json.dumps({k: meta[k] for k in ['name', 'selected_bin', 'bin_bounds_um', 'symbols_used']}, indent=2))


if __name__ == '__main__':
    main()
