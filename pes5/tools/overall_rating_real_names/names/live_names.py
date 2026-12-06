import json, struct, sys
j = json.load(sys.stdin)
f = open('/proc/3554/fd/21', 'r+b')
def rh(a):
    f.seek(a); return struct.unpack('<H', f.read(2))[0]
def ww(a, v):
    f.seek(a); f.write(struct.pack('<I', v))
for a, v in j['strings']:
    ww(a, v)
done = skip = 0
for guard, gv, words in j['groups']:
    if rh(guard) == gv:
        for a, v in words: ww(a, v)
        done += 1
    else:
        skip += 1
t = 0
for g_addr, gv, ws in j['text']:
    if rh(g_addr) == gv:
        for a, v in ws: ww(a, v)
        t += 1
f.flush()
print('groups written', done, 'skipped', skip, 'texts', t)
