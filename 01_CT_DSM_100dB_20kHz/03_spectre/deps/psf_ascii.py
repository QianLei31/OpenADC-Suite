"""Small reader for scalar/complex Spectre PSF ASCII saved signals."""
import re
import numpy as np
def read_psf(path):
    values={};active=False
    for line in path.read_text().splitlines():
        line=line.strip()
        if line=='VALUE':active=True;continue
        if not active or line=='END':continue
        m=re.match(r'^"([^"]+)"\s+(?:"[^"]+"\s+)?(.+)',line)
        if not m:continue
        name,rest=m.groups()
        try:
            if rest.startswith('('):
                nums=rest[1:rest.index(')')].split();v=complex(float(nums[0]),float(nums[1]))
            else:v=float(rest.split()[0])
        except (ValueError,IndexError):continue
        values.setdefault(name,[]).append(v)
    return {k:np.asarray(v) for k,v in values.items()}
