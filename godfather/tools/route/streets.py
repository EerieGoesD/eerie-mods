import struct,sys,json
d=open(sys.argv[1],'rb').read()
w=lambda a: struct.unpack_from('<I',d,a)[0]
S=w(0x5996F0); B=w(S+12)
nrec=w(B+20); sc=struct.unpack_from('<4f',d,B+24)
names_n=w(B+12)
noff=struct.unpack_from('<%dh'%names_n,d,B+0x28)
nbase=B+0x28+2*names_n
def cstr(a): return d[a:d.index(b'\0',a)].decode('latin1')
names=[cstr(nbase+o) for o in noff]
R=B+w(B+16)
def s(v,bits): v&=(1<<bits)-1; return v-(1<<bits) if v>>(bits-1) else v
nodes=[]
for i in range(nrec):
    w0,w1,w2,w3=struct.unpack_from('<4I',d,R+16*i)
    x=s(w0>>14,18)*sc[0]; y=s(w0>>2,12)*sc[1]
    zr=((w0<<30)|((w1>>2)&0x3fffc000))&0xffffffff
    z=s(zr>>14,18)*sc[2]; r=s(w1>>8,8)*sc[3]
    links=[(w1&0xff,w2>>22),((w2>>14)&0xff,(w2>>4)&0x3ff),(((w2&0xf)<<4)|(w3>>28),(w3>>18)&0x3ff),((w3>>10)&0xff,w3&0x3ff)]
    links=[(a,b) for a,b in links if a!=255]
    nodes.append({'x':round(x,2),'y':round(y,2),'z':round(z,2),'r':round(r,2),'links':links})
print('nodes',nrec,'names',names_n,names[:10],'scales',sc)
print(nodes[:3])
deg=[len(n['links']) for n in nodes]; import collections; print(collections.Counter(deg))
bad=sum(1 for n in nodes for a,b in n['links'] if b>=nrec or a>=names_n)
print('bad links',bad)
xs=[n['x'] for n in nodes]; zs=[n['z'] for n in nodes]; print('x',min(xs),max(xs),'z',min(zs),max(zs))
json.dump({'names':names,'nodes':nodes},open('streets.json','w'))
