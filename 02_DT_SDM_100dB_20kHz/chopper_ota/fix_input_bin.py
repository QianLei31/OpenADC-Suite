#!/usr/bin/env python3
"""Put the correct selected-bin model card on the chopped OTA1 input pair.

Edits exactly two things in a Spectre file that contains `subckt ota1_chop`:
  1. inserts the card cards/<name>.scs before the MIM wrapper subckt
     (unless a model of that name is already present);
  2. rewrites the MINP/MINN lines INSIDE ota1_chop only: same instance name
     and nodes, model -> <name>, geometry/delvto -> the card's instance
     parameters (make_bin_card.py). OTA2/OTA3 input pairs are untouched.
Output uses LF line endings.

Usage: python3 fix_input_bin.py <card.scs> <card.json> <in.scs> <out.scs>
"""
import json
import re
import sys


def main():
    card_path, meta_path, src, dst = sys.argv[1:5]
    meta = json.load(open(meta_path))
    name = meta['name']
    card = open(card_path).read().replace('\r\n', '\n').rstrip('\n')
    text = open(src).read().replace('\r\n', '\n')

    if not re.search(r'(?m)^model ' + re.escape(name) + r' ', text):
        anchor = '\nsubckt sky130_fd_pr__cap_mim_m3_1 '
        assert text.count(anchor) == 1, 'MIM wrapper anchor not found exactly once'
        text = text.replace(anchor, '\n' + card + anchor)

    s = text.index('subckt ota1_chop (')
    e = text.index('\nends ota1_chop', s)
    body = text[s:e]
    count = 0
    lines = body.split('\n')
    for i, line in enumerate(lines):
        m = re.match(r'^(MIN[PN] \([^)]*\)) \S+ .*$', line)
        if m:
            lines[i] = m.group(1) + ' ' + name + ' ' + meta['instance_parameters']
            count += 1
    assert count == 2, 'expected MINP and MINN in ota1_chop, found %d' % count
    text = text[:s] + '\n'.join(lines) + text[e:]

    with open(dst, 'w', newline='\n') as f:
        f.write(text)
    print('wrote %s (card %s, %s)' % (dst, name, meta['selected_bin']))


if __name__ == '__main__':
    main()
