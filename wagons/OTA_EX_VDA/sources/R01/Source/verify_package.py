#!/usr/bin/env python3
"""Verify the unpacked release against its SHA256SUMS.txt; no CAD is executed."""
from pathlib import Path
import hashlib,sys
root=Path(__file__).resolve().parents[1]
manifest=root/'SHA256SUMS.txt'
if not manifest.is_file():
    raise SystemExit('FAIL: SHA256SUMS.txt is missing')
fail=[]; count=0
for line in manifest.read_text().splitlines():
    expected,rel=line.split('  ',1); p=root/rel
    if not p.is_file(): fail.append((rel,'MISSING')); continue
    actual=hashlib.sha256(p.read_bytes()).hexdigest();count+=1
    if actual!=expected:fail.append((rel,'HASH MISMATCH'))
for item in fail:print('FAIL:',*item)
print(f'{"PASS" if not fail else "FAIL"}: {count} files checked, {len(fail)} failures')
sys.exit(bool(fail))
