# List every place the game's code forms an address inside the given ranges (lui+offset pairs and gp-relative).
import sys, struct
d = open('CAN.GAM', 'rb').read()[0x800:]
BASE, GP = 0x80010000, 0x800775DC
ranges = [(int(a, 16), int(b, 16)) for a, b in (r.split('-') for r in sys.argv[1:])]
def inr(a): return any(lo & 0x1fffff <= a & 0x1fffff < hi & 0x1fffff for lo, hi in ranges)
hits = []
lui = {}
for i in range(0, len(d) - 3, 4):
    w = struct.unpack_from('<I', d, i)[0]; pc = BASE + i
    op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31; imm = w & 0xffff; simm = imm - 0x10000 if imm & 0x8000 else imm
    if op == 0x0f: lui[rt] = (imm << 16, pc); continue
    if op in (0x09, 0x08) or 0x20 <= op <= 0x2e or op in (0x32, 0x3a):
        if rs == 28: a = (GP + simm) & 0xffffffff
        elif rs in lui and pc - lui[rs][1] <= 0x40: a = (lui[rs][0] + simm) & 0xffffffff
        else: a = None
        if a is not None and inr(a): hits.append((pc, a))
    if op == 0x0d and rs in lui and pc - lui[rs][1] <= 0x40:
        a = lui[rs][0] | imm
        if inr(a): hits.append((pc, a))
for pc, a in hits: print(hex(pc), hex(a))
print(len(hits), 'hits')
