import mmap,struct,os,sys,time
sys.path.insert(0,"/home/deck/gf_work")
from refpack import unpack
os.makedirs("/home/deck/gf_work/chunks",exist_ok=True)
f=open("/home/deck/gf_work/GODFATH1.VIV","rb"); m=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
magic,size,count,hl=struct.unpack_from("<4sIII",m,0)
ents=sorted(struct.unpack_from("<III",m,16+i*12) for i in range(count))
log=open("/home/deck/gf_work/unpack.log","w")
t=time.time(); n=0; tot=0
for k,(o,s,h) in enumerate(ents):
    rel=0x800
    while rel<s:
        p=o+rel
        if m[p+1]==0xfb and m[p] in (0x10,0x11,0x90,0x91):
            try:
                d,end=unpack(m,p)
                open("/home/deck/gf_work/chunks/%08x_%06x.bin"%(h,rel),"wb").write(d)
                n+=1; tot+=len(d)
                rel=((end-o)+0x7ff)&~0x7ff
                continue
            except Exception as e:
                log.write("ERR %08x %x %s\n"%(h,rel,e))
        rel+=0x800
    # raw copy too, for uncompressed chunks
    open("/home/deck/gf_work/chunks/%08x_raw.bin"%h,"wb").write(m[o:o+s])
    if k%50==0:
        log.write("%d/%d files, %d chunks, %d MB, %.0fs\n"%(k,len(ents),n,tot>>20,time.time()-t)); log.flush()
log.write("DONE %d chunks %d MB %.0fs\n"%(n,tot>>20,time.time()-t)); log.flush()
