import struct, sys, json
d = open(sys.argv[1], 'rb').read()
ents = []
for a in range(0x1900000, 0x1a80000, 4):
    idx, la, lb, p = struct.unpack_from('<IHHI', d, a)
    q = p & 0x1ffffff
    if p >> 25 or not (0x1900000 <= q < 0x1a80000) or la == 0 or la > 400 or idx > 0xffff: continue
    s = d[q:q+la]
    if len(s) == la and s[-1] == 0 and 0 not in s[:-1]:
        try:
            t = s[:-1].decode('utf-8')
        except UnicodeDecodeError:
            continue
        if lb == len(t):
            ents.append((a, idx, la, lb, p, t))
print(len(ents), file=sys.stderr)
json.dump(ents, open('names/text_entries.json', 'w'))
