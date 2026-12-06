import json, struct, sys
j = json.load(sys.stdin)
f = open('/proc/3554/fd/21', 'r+b')
def rd(a):
    f.seek(a); return struct.unpack('<I', f.read(4))[0]
bad = [(hex(a), hex(rd(a)), hex(o)) for a, o, n in j['hooks'] if rd(a) not in (o, n)]
if bad:
    print('hook mismatch', bad); sys.exit(1)
nz = [hex(a) for a, v in j['words'] if rd(a) not in (0, v)]
if nz:
    print('cave area not free', nz[:5]); sys.exit(1)
for a, v in j['words']:
    f.seek(a); f.write(struct.pack('<I', v))
for a, o, n in j['hooks']:
    f.seek(a); f.write(struct.pack('<I', n))
f.flush()
print('written', len(j['words']), 'words; hooks', [(hex(a), hex(rd(a))) for a, o, n in j['hooks']])
