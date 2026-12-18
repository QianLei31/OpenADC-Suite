#!/usr/bin/env python3
"""Replace subckt ota1_chop in a Spectre netlist with a new OTA block
(ota_to_spectre.py output). Model cards already present in the target are
not duplicated; everything else in the target is left untouched.

Usage: python3 insert_ota.py <target.scs> <ota_block.scs> <out.scs>
"""
import re
import sys


def main():
    target, block_path, dst = sys.argv[1:4]
    text = open(target).read().replace('\r\n', '\n')
    block = open(block_path).read().replace('\r\n', '\n')
    existing = set(re.findall(r'(?m)^model (\S+) ', text))

    # split block into top-level statements: model cards and subckts
    parts = []
    for line in block.split('\n'):
        if line.startswith('model ') or line.startswith('subckt ') or not parts:
            parts.append(line + '\n')
        else:
            parts[-1] += line + '\n'
    keep = []
    dropped = 0
    for p in parts:
        if not p.strip():
            continue
        m = re.match(r'model (\S+) ', p)
        if m and m.group(1) in existing:
            dropped += 1
            continue
        keep.append(p.rstrip('\n'))
    new_block = '\n'.join(keep)

    s = text.index('subckt ota1_chop (')
    e = text.index('\nends ota1_chop', s) + len('\nends ota1_chop')
    text = text[:s] + new_block + text[e:]
    assert text.count('subckt ota1_chop (') == 1
    with open(dst, 'w', newline='\n') as f:
        f.write(text)
    print('wrote %s (reused %d existing cards, added %d new statements)' % (dst, dropped, len(keep)))


if __name__ == '__main__':
    main()
