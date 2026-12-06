"""Write build.py's live.json into the running PCSX2 on the Deck.
Usage (on the Deck): python3 live_write.py <pcsx2 pid> <fd of /dev/shm/pcsx2_*> < live.json
Checks every hook still holds its original (or already new) word and the cave is free first.
Add --replace to overwrite an earlier test version: hooks may then hold any jal into
the patch's own area and its data and code are cleared first; the runtime areas are kept.
The area comes from live.json ("area": [start, end of code, end of area]); without it,
Map Collectibles' 0x0F0000 / 0x0F8000 / 0x100000."""
import json, struct, sys
pid, fd = sys.argv[1], sys.argv[2]
replace = '--replace' in sys.argv
j = json.load(sys.stdin)
A0, A1, A2 = j.get('area', (0x0F0000, 0x0F8000, 0x100000))
f = open('/proc/%s/fd/%s' % (pid, fd), 'r+b')
def rd(a):
    f.seek(a); return struct.unpack('<I', f.read(4))[0]
def mine(v):
    return replace and (v >> 26) == 3 and A0 <= ((v & 0x3FFFFFF) << 2) < A2
bad = [(hex(a), hex(rd(a)), hex(o)) for a, o, n in j['hooks'] if rd(a) not in (o, n) and not mine(rd(a))]
if bad:
    print('hook mismatch', bad); sys.exit(1)
if replace:
    for a, o, n in j['hooks']:
        f.seek(a); f.write(struct.pack('<I', o))
    f.seek(A0); f.write(bytes(A1 - A0)); f.flush()   # data and code only; runtime areas are kept
nz = [hex(a) for a, v in j['words'] if rd(a) not in (0, v)]
if nz:
    print('cave area not free', nz[:5]); sys.exit(1)
for a, v in j['words']:
    f.seek(a); f.write(struct.pack('<I', v))
for a, o, n in j['hooks']:
    f.seek(a); f.write(struct.pack('<I', n))
f.flush()
print('written', len(j['words']), 'words; hooks', [(hex(a), hex(rd(a))) for a, o, n in j['hooks']])
