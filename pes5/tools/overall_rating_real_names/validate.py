# Same checks as PCSX2/pcsx2_patches .github/scripts/validate_patches.py
import re, sys
def clean(l): return (l[:l.index('//')] if '//' in l else l).strip()
for path in sys.argv[1:]:
    ok = True
    for n, line in enumerate(open(path, encoding='utf-8'), 1):
        raw = line.replace('\r', '').replace('\n', '')
        if raw != line.strip(): print(path, n, 'whitespace', repr(raw)); ok = False; break
        c = clean(line)
        if not c or (c.startswith('[') and c.endswith(']')): continue
        if re.match(r'^(\s*(gametitle|comment|gsaspectratio|gsinterlacemode|author|description)\s*=)', line, re.I):
            k = c.split('=')[0]
            if k != k.lower(): print(path, n, 'keyword'); ok = False; break
            continue
        if c.startswith('patch'):
            if not re.match(r'^patch=(0|1|2|3),(EE|IOP),[0-9A-Fa-f]{1,8},(byte|short|word|double|extended|beshort|beword|bedouble|bytes),[0-9A-Fa-f]{1,8}', line):
                print(path, n, 'patch format', raw); ok = False; break
            continue
        print(path, n, 'unknown line', raw); ok = False; break
    print(path, 'OK' if ok else 'FAIL')
