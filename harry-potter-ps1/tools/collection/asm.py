import re

REG = {n: i for i, n in enumerate(
    ["zero","at","v0","v1","a0","a1","a2","a3","t0","t1","t2","t3","t4","t5","t6","t7",
     "s0","s1","s2","s3","s4","s5","s6","s7","t8","t9","k0","k1","gp","sp","fp","ra"])}

def hi(x):
    return ((x + 0x8000) >> 16) & 0xffff

def lo(x):
    return x & 0xffff

def assemble(base, src):
    """Two-pass assembler for a small MIPS subset. Returns {addr: word}."""
    lines = []
    for raw in src.strip().splitlines():
        s = raw.split(";")[0].strip()
        if s:
            lines.append(s)
    labels, pc = {}, base
    for s in lines:
        if s.endswith(":"):
            labels[s[:-1]] = pc
        else:
            pc += 4
    out, pc = {}, base

    def val(t):
        t = t.strip()
        m = re.fullmatch(r"(hi|lo)\((\w+)\)", t)
        if m:
            v = labels[m.group(2)] if m.group(2) in labels else int(m.group(2), 0)
            return hi(v) if m.group(1) == "hi" else lo(v)
        if t in labels:
            return labels[t]
        return int(t, 0)

    def r(t):
        return REG[t.strip()]

    def f(t):
        t = t.strip()
        assert t.startswith("$f"), t
        return int(t[2:])

    for s in lines:
        if s.endswith(":"):
            continue
        parts = s.split(None, 1)
        op = parts[0]
        args = [a.strip() for a in parts[1].split(",")] if len(parts) > 1 else []

        def br(target):
            off = (val(target) - (pc + 4)) >> 2
            assert -0x8000 <= off < 0x8000, s
            return off & 0xffff

        def mem(a):
            m = re.fullmatch(r"(.+)\((\w+)\)", a)
            return val(m.group(1)) & 0xffff, r(m.group(2))

        if op == "nop":
            w = 0
        elif op in ("addiu", "slti", "sltiu", "andi", "ori", "xori", "daddiu"):
            code = {"addiu": 9, "slti": 10, "sltiu": 11, "andi": 12, "ori": 13, "xori": 14, "daddiu": 0x19}[op]
            w = (code << 26) | (r(args[1]) << 21) | (r(args[0]) << 16) | (val(args[2]) & 0xffff)
        elif op == "lui":
            w = (0x0f << 26) | (r(args[0]) << 16) | (val(args[1]) & 0xffff)
        elif op in ("lw", "sw", "ld", "sd", "lq", "sq", "lbu", "sb", "lhu", "sh", "lh", "lb"):
            code = {"lw": 0x23, "sw": 0x2b, "ld": 0x37, "sd": 0x3f, "lq": 0x1e, "sq": 0x1f,
                    "lbu": 0x24, "sb": 0x28, "lhu": 0x25, "sh": 0x29, "lh": 0x21, "lb": 0x20}[op]
            imm, base_r = mem(args[1])
            w = (code << 26) | (base_r << 21) | (r(args[0]) << 16) | imm
        elif op in ("addu", "subu", "daddu", "slt", "sltu", "or", "and", "movn", "movz"):
            fn = {"addu": 0x21, "subu": 0x23, "daddu": 0x2d, "slt": 0x2a, "sltu": 0x2b, "or": 0x25, "and": 0x24,
                  "movn": 0x0b, "movz": 0x0a}[op]
            w = (r(args[1]) << 21) | (r(args[2]) << 16) | (r(args[0]) << 11) | fn
        elif op in ("div", "divu"):
            fn = {"div": 0x1a, "divu": 0x1b}[op]
            w = (r(args[0]) << 21) | (r(args[1]) << 16) | fn
        elif op in ("sll", "srl", "sra"):
            fn = {"sll": 0, "srl": 2, "sra": 3}[op]
            w = (r(args[1]) << 16) | (r(args[0]) << 11) | ((val(args[2]) & 31) << 6) | fn
        elif op == "mflo":
            w = (r(args[0]) << 11) | 0x12
        elif op == "mfhi":
            w = (r(args[0]) << 11) | 0x10
        elif op == "jr":
            w = (r(args[0]) << 21) | 8
        elif op == "jalr":            # jalr rd,rs
            w = (r(args[1]) << 21) | (r(args[0]) << 11) | 9
        elif op in ("beq", "bne"):
            code = 4 if op == "beq" else 5
            w = (code << 26) | (r(args[0]) << 21) | (r(args[1]) << 16) | br(args[2])
        elif op in ("j", "jal"):
            code = 2 if op == "j" else 3
            w = (code << 26) | ((val(args[0]) >> 2) & 0x3ffffff)
        elif op in ("sllv", "srlv"):
            fn = {"sllv": 4, "srlv": 6}[op]
            w = (r(args[2]) << 21) | (r(args[1]) << 16) | (r(args[0]) << 11) | fn
        elif op in ("xor", "nor"):
            fn = {"xor": 0x26, "nor": 0x27}[op]
            w = (r(args[1]) << 21) | (r(args[2]) << 16) | (r(args[0]) << 11) | fn
        elif op == "mult":
            w = (r(args[1]) << 21) | (r(args[2]) << 16) | (r(args[0]) << 11) | 0x18
        elif op in ("blez", "bgtz"):
            code = 6 if op == "blez" else 7
            w = (code << 26) | (r(args[0]) << 21) | br(args[1])
        elif op in ("bltz", "bgez"):
            code = 0 if op == "bltz" else 1
            w = (1 << 26) | (r(args[0]) << 21) | (code << 16) | br(args[1])
        elif op in ("lwc1", "swc1"):
            code = 0x31 if op == "lwc1" else 0x39
            imm, base_r = mem(args[1])
            ft = f(args[0])
            w = (code << 26) | (base_r << 21) | (ft << 16) | imm
        elif op in ("add.s", "sub.s", "mul.s", "div.s"):
            fn = {"add.s": 0, "sub.s": 1, "mul.s": 2, "div.s": 3}[op]
            w = (0x11 << 26) | (0x10 << 21) | (f(args[2]) << 16) | (f(args[1]) << 11) | (f(args[0]) << 6) | fn
        elif op == "sqrt.s":          # the EE reads the source from ft; it is put in fs as well
            w = (0x11 << 26) | (0x10 << 21) | (f(args[1]) << 16) | (f(args[1]) << 11) | (f(args[0]) << 6) | 4
        elif op in ("abs.s", "mov.s", "neg.s", "cvt.w.s"):
            fn = {"abs.s": 5, "mov.s": 6, "neg.s": 7, "cvt.w.s": 0x24}[op]
            w = (0x11 << 26) | (0x10 << 21) | (f(args[1]) << 11) | (f(args[0]) << 6) | fn
        elif op == "cvt.s.w":
            w = (0x11 << 26) | (0x14 << 21) | (f(args[1]) << 11) | (f(args[0]) << 6) | 0x20
        elif op in ("c.eq.s", "c.lt.s", "c.le.s"):
            fn = {"c.eq.s": 0x32, "c.lt.s": 0x34, "c.le.s": 0x36}[op]
            w = (0x11 << 26) | (0x10 << 21) | (f(args[1]) << 16) | (f(args[0]) << 11) | fn
        elif op in ("bc1f", "bc1t"):
            w = (0x11 << 26) | (8 << 21) | ((1 if op == "bc1t" else 0) << 16) | br(args[0])
        elif op in ("mtc1", "mfc1"):
            w = (0x11 << 26) | ((4 if op == "mtc1" else 0) << 21) | (r(args[0]) << 16) | (f(args[1]) << 11)
        elif op == ".word":
            w = val(args[0]) & 0xffffffff
        else:
            raise ValueError("unknown op: " + s)
        out[pc] = w
        pc += 4
    return out, labels
