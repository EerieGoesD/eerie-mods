def unpack(src, i=0):
    b0=src[i]; b1=src[i+1]
    assert b1==0xfb, "not refpack"
    n=4 if b0&0x80 else 3
    i+=2
    if b0&0x01: i+=n
    size=int.from_bytes(src[i:i+n],"big"); i+=n
    out=bytearray()
    while len(out)<size:
        c=src[i]
        if c<0x80:
            d=src[i+1]; p=c&3; dist=((c&0x60)<<3)+d+1; cnt=((c>>2)&7)+3; i+=2
        elif c<0xc0:
            d=src[i+1]; e=src[i+2]; p=d>>6; dist=((d&0x3f)<<8)+e+1; cnt=(c&0x3f)+4; i+=3
        elif c<0xe0:
            d=src[i+1]; e=src[i+2]; f=src[i+3]; p=c&3; dist=((c&0x10)<<12)+(d<<8)+e+1; cnt=((c&0x0c)<<6)+f+5; i+=4
        elif c<0xfc:
            p=((c&0x1f)<<2)+4; cnt=0; i+=1
        else:
            p=c&3; cnt=0; i+=1
            out+=src[i:i+p]; i+=p; break
        out+=src[i:i+p]; i+=p
        if cnt:
            s=len(out)-dist
            if dist>=cnt: out+=out[s:s+cnt]
            else:
                for k in range(cnt): out.append(out[s+k])
    return bytes(out), i
