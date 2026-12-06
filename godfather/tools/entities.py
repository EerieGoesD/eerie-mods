import glob,struct,re,json,sys
def rel(d,i):
    s=struct.unpack_from("<i",d,i)[0]
    return i+s if -0x100000<s<0 else None
def cstr(d,i):
    m=re.match(rb"[\x20-\x7e]{1,80}",d[i:i+80]); return m.group().decode() if m else ""
def entities(want):
    out=[]
    for fn in sorted(glob.glob("/home/deck/gf_work/chunks/*.bin")):
        d=open(fn,"rb").read()
        i=d.find(b"GmiS")
        while i!=-1:
            try:
                n=struct.unpack_from("<I",d,i+0x10)[0]
                if 0<n<5000:
                    offs=struct.unpack_from("<%dI"%n,d,i+0x28)
                    for o in offs:
                        a=i+o
                        t=struct.unpack_from("<I",d,a+0x10)[0]
                        if t not in want: continue
                        ncomp=d[a+0xb] if d[a+8]==3 else d[a+0xb]
                        comps=[]
                        j=a+0x14
                        while True:
                            p=rel(d,j)
                            if p is None: break
                            comps.append(p); j+=4
                        e={"fn":fn.split("/")[-1],"a":a,"type":"%08x"%t,"id":d[rel(d,a+0xc):rel(d,a+0xc)+16].hex(),"comps":{}}
                        for p in comps:
                            ct=struct.unpack_from("<I",d,p)[0]
                            e["comps"].setdefault("%08x"%ct,p)
                        cs=e["comps"].get("b390b11a")
                        if cs:
                            m=rel(d,cs+8)
                            if m: e["pos"]=[round(v,3) for v in struct.unpack_from("<3f",d,m+0x30)]
                        dc=e["comps"].get("0a7039c8")
                        if dc:
                            s=rel(d,dc+0xc); e["dname"]=cstr(d,s) if s else ""
                            e["dhp"]=struct.unpack_from("<f",d,dc+8)[0]
                        rc=e["comps"].get("3fb43b57")
                        if rc: e["reward"]=list(struct.unpack_from("<4I",d,rc+0x8)); e["rref"]=d[rel(d,rc+8):rel(d,rc+8)+16].hex() if rel(d,rc+8) else ""
                        out.append(e)
            except Exception as ex: pass
            i=d.find(b"GmiS",i+4)
    return out
if __name__=="__main__":
    want={int(x,16) for x in sys.argv[1].split(",")}
    r=entities(want)
    json.dump(r,open(sys.argv[2],"w"))
    print(len(r))
