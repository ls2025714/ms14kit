# -*- coding: utf-8 -*-
"""Restore newline-containing attribute values that lxml normalized to spaces.

Usage: python fix_newlines_any.py <orig_xml> <edited_xml>
Modifies edited_xml in place.
"""
import re
import sys

orig = open(sys.argv[1], "rb").read()
tgt = open(sys.argv[2], "rb").read()

# all attributes of orig that contain raw newlines
ms = list(re.finditer(rb'([A-Za-z0-9_-]+)="([^"]*)"', orig))
pairs = [(m.group(1), m.group(2)) for m in ms if b"\n" in m.group(2)]

fixed = 0
miss = 0
for name, val in pairs:
    norm = val.replace(b"\r", b" ").replace(b"\n", b" ")
    key = name + b'="' + norm + b'"'
    if key in tgt:
        tgt = tgt.replace(key, name + b'="' + val + b'"')
        fixed += 1
    else:
        miss += 1

open(sys.argv[2], "wb").write(tgt)
print("newline attr restore: fixed", fixed, "miss", miss, "of", len(pairs))
