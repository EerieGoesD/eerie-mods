import struct, sys
from emu import Emu
d = open(sys.argv[1] if len(sys.argv) > 1 else 'ram_lu.bin', 'rb').read()
TEAM = 0x8a6518
def role(c):
    if c == 0: return 0
    if c == 5: return 3
    if c == 4: return 2
    if c < 8: return 1
    if c == 8: return 4
    if c == 9: return 5
    if c < 15: return 6
    if c == 15: return 7
    if c == 16: return 8
    if c < 22: return 9
    if c == 22: return 10
    if c == 23: return 11
    if c < 29: return 12
    if c == 29: return 13
    if c == 30: return 14
    if c < 36: return 15
    if c < 41: return 16
    return 0
RN = ['GK','CB','CWP','ASW','LB','RB','DMF','LWB','RWB','CMF','LMF','RMF','AMF','LWF','RWF','SS','CF']
w = lambda a: struct.unpack('<I', d[a:a+4])[0]
cs = lambda a: d[a&0x1ffffff:(a&0x1ffffff)+16].split(b'\0')[0].decode('latin1')
idx = d[TEAM+1994]
blk = TEAM + 2142 + idx*171
#print('block idx', idx, 'cur cells', list(d[blk+21:blk+32]))
if __name__ == '__main__':
  SCR = 0x700000
  out = []
  for f in range(8):
      p = w(0x8a0e00+4*f) & 0x1ffffff
      vi = 0
      while d[p] < 22:
          fam, lev, num = d[p:p+3]
          e = Emu(d)
          e.m[SCR:SCR+171] = d[blk:blk+171]
          e.call(0x880230, (0, SCR, fam, lev, 0), sp=0x7f0000)
          cells = list(e.m[SCR+21:SCR+32])
          out.append((f, vi, fam, lev, num, cells))
          print(cs(w(0x8a11a0+4*f)), f, vi, 'fam', fam, 'lev', lev, cs(w(0x8a11d0+4*fam))[0]+'-%d' % (num+1), cells, [RN[role(c)] for c in cells], e.steps)
          p += 3; vi += 1
  import json
  json.dump(out, open('variants.json', 'w'))
