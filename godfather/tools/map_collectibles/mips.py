import struct

R = ["zero","at","v0","v1","a0","a1","a2","a3","t0","t1","t2","t3","t4","t5","t6","t7",
     "s0","s1","s2","s3","s4","s5","s6","s7","t8","t9","k0","k1","gp","sp","fp","ra"]

I_OPS = {0x08:"addi",0x09:"addiu",0x0a:"slti",0x0b:"sltiu",0x0c:"andi",0x0d:"ori",0x0e:"xori",
         0x18:"daddi",0x19:"daddiu"}
MEM_OPS = {0x20:"lb",0x21:"lh",0x22:"lwl",0x23:"lw",0x24:"lbu",0x25:"lhu",0x26:"lwr",0x27:"lwu",
           0x28:"sb",0x29:"sh",0x2a:"swl",0x2b:"sw",0x2e:"swr",0x37:"ld",0x3f:"sd",0x1e:"lq",0x1f:"sq",
           0x31:"lwc1",0x39:"swc1",0x1a:"ldl",0x1b:"ldr",0x2c:"sdl",0x2d:"sdr",0x33:"pref"}
SPECIAL = {0x00:"sll",0x02:"srl",0x03:"sra",0x04:"sllv",0x06:"srlv",0x07:"srav",0x08:"jr",0x09:"jalr",
           0x0a:"movz",0x0b:"movn",0x0c:"syscall",0x0d:"break",0x0f:"sync",0x10:"mfhi",0x11:"mthi",0x12:"mflo",0x13:"mtlo",
           0x14:"dsllv",0x16:"dsrlv",0x17:"dsrav",0x18:"mult",0x19:"multu",0x1a:"div",0x1b:"divu",
           0x20:"add",0x21:"addu",0x22:"sub",0x23:"subu",0x24:"and",0x25:"or",0x26:"xor",0x27:"nor",
           0x2a:"slt",0x2b:"sltu",0x2c:"dadd",0x2d:"daddu",0x2e:"dsub",0x2f:"dsubu",
           0x38:"dsll",0x3a:"dsrl",0x3b:"dsra",0x3c:"dsll32",0x3e:"dsrl32",0x3f:"dsra32"}

def s16(x):
    return x - 0x10000 if x & 0x8000 else x

def dis(w, pc):
    op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31; rd = (w >> 11) & 31
    sa = (w >> 6) & 31; fn = w & 63; imm = w & 0xffff
    if w == 0: return "nop"
    if op == 0:
        n = SPECIAL.get(fn, "spec%02x" % fn)
        if fn in (0, 2, 3, 0x38, 0x3a, 0x3b, 0x3c, 0x3e, 0x3f):
            return "%s %s,%s,%d" % (n, R[rd], R[rt], sa)
        if fn == 8: return "jr %s" % R[rs]
        if fn == 9: return "jalr %s,%s" % (R[rd], R[rs])
        if fn in (0x10, 0x12): return "%s %s" % (n, R[rd])
        if fn in (0x18, 0x19, 0x1a, 0x1b): return "%s %s,%s" % (n, R[rs], R[rt])
        if fn in (4, 6, 7, 0x14, 0x16, 0x17): return "%s %s,%s,%s" % (n, R[rd], R[rt], R[rs])
        return "%s %s,%s,%s" % (n, R[rd], R[rs], R[rt])
    if op == 2: return "j 0x%x" % (((pc + 4) & 0xf0000000) | ((w & 0x3ffffff) << 2))
    if op == 3: return "jal 0x%x" % (((pc + 4) & 0xf0000000) | ((w & 0x3ffffff) << 2))
    if op in (4, 5, 0x14, 0x15):
        n = {4: "beq", 5: "bne", 0x14: "beql", 0x15: "bnel"}[op]
        return "%s %s,%s,0x%x" % (n, R[rs], R[rt], pc + 4 + (s16(imm) << 2))
    if op in (6, 7, 0x16, 0x17):
        n = {6: "blez", 7: "bgtz", 0x16: "blezl", 0x17: "bgtzl"}[op]
        return "%s %s,0x%x" % (n, R[rs], pc + 4 + (s16(imm) << 2))
    if op == 1:
        n = {0: "bltz", 1: "bgez", 2: "bltzl", 3: "bgezl", 0x10: "bltzal", 0x11: "bgezal"}.get(rt, "regimm%d" % rt)
        return "%s %s,0x%x" % (n, R[rs], pc + 4 + (s16(imm) << 2))
    if op == 0x0f: return "lui %s,0x%x" % (R[rt], imm)
    if op in I_OPS:
        v = imm if op in (0x0c, 0x0d, 0x0e) else s16(imm)
        return "%s %s,%s,%s" % (I_OPS[op], R[rt], R[rs], hex(v) if op in (0x0c, 0x0d, 0x0e) else v)
    if op in MEM_OPS:
        rn = ("$f%d" % rt) if op in (0x31, 0x39) else R[rt]
        return "%s %s,%d(%s)" % (MEM_OPS[op], rn, s16(imm), R[rs])
    if op == 0x11: return cop1(w, pc)
    if op == 0x10: return "cop0 %08x" % w
    if op == 0x12: return "cop2 %08x" % w
    if op == 0x1c: return "mmi %08x" % w
    return "op%02x %08x" % (op, w)

COP1_S = {0: "add.s", 1: "sub.s", 2: "mul.s", 3: "div.s", 4: "sqrt.s", 5: "abs.s", 6: "mov.s", 7: "neg.s",
          0x16: "rsqrt.s", 0x18: "adda.s", 0x19: "suba.s", 0x1a: "mula.s", 0x1c: "madd.s", 0x1d: "msub.s",
          0x1e: "madda.s", 0x1f: "msuba.s", 0x24: "cvt.w.s", 0x28: "max.s", 0x29: "min.s",
          0x30: "c.f.s", 0x32: "c.eq.s", 0x34: "c.lt.s", 0x36: "c.le.s"}

def cop1(w, pc):
    rs = (w >> 21) & 31; rt = (w >> 16) & 31; fs = (w >> 11) & 31; fd = (w >> 6) & 31; fn = w & 63
    if rs == 0: return "mfc1 %s,$f%d" % (R[rt], fs)
    if rs == 4: return "mtc1 %s,$f%d" % (R[rt], fs)
    if rs == 2: return "cfc1 %s,$%d" % (R[rt], fs)
    if rs == 6: return "ctc1 %s,$%d" % (R[rt], fs)
    if rs == 8:
        n = ["bc1f", "bc1t", "bc1fl", "bc1tl"][rt & 3]
        return "%s 0x%x" % (n, pc + 4 + (s16(w & 0xffff) << 2))
    if rs == 0x14 and fn == 0x20: return "cvt.s.w $f%d,$f%d" % (fd, fs)
    if rs == 0x10 and fn in COP1_S:
        n = COP1_S[fn]
        if fn >= 0x30: return "%s $f%d,$f%d" % (n, fs, rt)
        if fn in (4, 0x16): return "%s $f%d,$f%d,$f%d" % (n, fd, fs, rt)
        if fn in (5, 6, 7, 0x24): return "%s $f%d,$f%d" % (n, fd, fs)
        if fn in (0x18, 0x19, 0x1a, 0x1e, 0x1f): return "%s $f%d,$f%d" % (n, fs, rt)
        return "%s $f%d,$f%d,$f%d" % (n, fd, fs, rt)
    return "cop1 %08x" % w

def word(d, a):
    return struct.unpack_from("<I", d, a)[0]

def listing(d, start, end):
    out = []
    for a in range(start, end, 4):
        out.append("%08x: %08x  %s" % (a, word(d, a), dis(word(d, a), a)))
    return "\n".join(out)
