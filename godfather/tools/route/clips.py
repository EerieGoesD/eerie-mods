import struct,sys
d=open(sys.argv[1],'rb').read()
w=lambda a: struct.unpack_from('<I',d,a)[0] if 0<=a<len(d)-4 else 0
f=lambda a: struct.unpack_from('<f',d,a)[0]
def name(c):
    p=w(c+8)
    if not (0<p<0x2000000): return None
    t=d[p+8:p+40]
    return t.split(b'\0')[0].decode('latin1','replace')
out=[]
for c in range(0x1000000,0x2000000,4):
    if w(c+4)!=0x5B9DD0: continue
    par=w(c+68)
    if not (0<par<0x2000000) or name(par)!='lvl_mission': continue
    out.append((w(c+84)&0xffff,c,name(c),f(c+28),f(c+32),f(c+12)))
out.sort()
print(len(out),'clips in lvl_mission')
for o in out: print(hex(o[0]),hex(o[1]),o[2],'%.1f %.1f a=%.3f'%o[3:])
