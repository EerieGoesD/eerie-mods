import json, struct, sys
j = json.load(sys.stdin)
f = open('/proc/3554/fd/21', 'r+b')
for a, v in j:
    f.seek(a + 2); f.write(bytes([(v >> 16) & 0xff]))
f.flush()
f.seek(j[0][0]); print(hex(struct.unpack('<I', f.read(4))[0]), len(j))
