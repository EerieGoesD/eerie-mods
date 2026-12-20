# Checks areas.shift_rules against every area load logged with a known save: for each object in the base log, the
# number the rules give must be the number it got in that load. Needs st/deck_hedwig.bin (the user's RAM) and
# st/test_saveblock.bin (the test copy's save block).
import json, struct, sys
sys.path.insert(0, 'collection')
from areas import load_allocs, shift_rules, moved
al = load_allocs(); rules = shift_rules(al)
u = open('st/deck_hedwig.bin', 'rb').read()
user = u[0x81184:0x81184 + 0x1800]
test = open('st/test_saveblock.bin', 'rb').read()
blocks = {}; a = 0x6ac7c; fb = 0x100
while struct.unpack_from('<I', u, a)[0]:
    lv, mp, nb, nf = struct.unpack_from('<4I', u, a); blocks['L%dM%d' % (lv, mp)] = (fb, nf); fb += nf; a += 16
def with_story(b):
    blk = bytearray(user); blk[0x14F5:0x14F5 + 32] = b * 32; return blk
def with_own(m, on):
    blk = bytearray(user); lo, n = blocks[m]
    for f in range(lo, lo + n):
        if on: blk[0x14F5 + (f >> 3)] |= 1 << (f & 7)
        else: blk[0x14F5 + (f >> 3)] &= ~(1 << (f & 7)) & 0xff
    return blk
cases = [('test copy', al, lambda m: test), ('user save', json.load(open('alloc_feathers.json')), lambda m: user),
         ('story all set', json.load(open('survey_S.json')), lambda m: with_story(b'\xff')),
         ('story all clear', json.load(open('survey_C.json')), lambda m: with_story(b'\0'))]
def all_set(story):
    blk = bytearray(user); blk[0x14F5 + 32:0x14F5 + 2520 // 8] = b'\xff' * (2520 // 8 - 32)
    if story: blk[0x14F5:0x14F5 + 32] = b'\xff' * 32
    return blk
cases += [('every area set', json.load(open('survey_allU.json')), lambda m: all_set(0)),
          ('everything set', json.load(open('survey_allS.json')), lambda m: all_set(1))]
mf = json.load(open('survey_mapflags.json'))
for on in (0, 1):
    cases.append(('own flags %s' % ('set' if on else 'clear'), {k[:-2]: v for k, v in mf.items() if k.endswith('_%d' % on)},
                  lambda m, on=on: with_own(m, on)))
bad = 0; checked = 0
for label, logs, blkf in cases:
    for m, log in logs.items():
        blk = blkf(m)
        flag = lambda k: blk[0x14F5 + (k >> 3)] >> (k & 7) & 1
        got = {}
        for f, s, x, z in log: got.setdefault((x, z, s), []).append(f)    # two things can share a spot
        for f, s, x, z in al[m]:
            k = (x, z, s)
            if not got.get(k): continue
            g = got[k].pop(0)
            checked += 1
            want = moved(f, rules.get(m, []), flag)
            if want != g:
                bad += 1
                print('%-16s %s %s base %d: rules give %d, the game gave %d' % (label, m, s, f, want, g))
print('checked %d objects, %d wrong' % (checked, bad))
