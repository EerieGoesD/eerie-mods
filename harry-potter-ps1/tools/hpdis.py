# MIPS helpers for the HP1 PS1 RAM dump: disassemble, and find code that builds an address with lui+addiu/ori or lui+load/store.
import struct, capstone
from capstone import mips
MD = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)
MD.detail = True
RAM = None
def load(path='ram1.bin'):
    global RAM
    RAM = open(path, 'rb').read()[:0x200000]
    return RAM
def w(a):
    return struct.unpack_from('<I', RAM, a & 0x1fffff)[0]
def dis(a, n=40):
    """Disassemble n words; words capstone cannot decode are shown as .word (capstone stops at them otherwise)."""
    out = []
    end = a + n * 4
    while a < end:
        got = False
        for i in MD.disasm(RAM[a & 0x1fffff:(a & 0x1fffff) + (end - a)], a):
            out.append('%08x: %-8s %s' % (i.address, i.mnemonic, i.op_str))
            a = i.address + 4
            got = True
        if a < end:
            out.append('%08x: .word    0x%08x' % (a, w(a)))
            a += 4
    return '\n'.join(out)
def refs(target, lo=0x10000, hi=0x79000, window=12):
    """Return addresses of instructions that form `target` from a lui in the last `window` instructions."""
    hits = []
    hi16 = ((target + 0x8000) >> 16) & 0xffff
    lo16 = target & 0xffff
    for a in range(lo, hi, 4):
        x = w(a)
        if (x >> 26) == 0x0f and (x & 0xffff) in (hi16, (target >> 16) & 0xffff):
            rt = (x >> 16) & 31
            for b in range(a + 4, a + 4 * window, 4):
                y = w(b)
                op = y >> 26
                rs = (y >> 21) & 31
                imm = y & 0xffff
                simm = imm - 0x10000 if imm & 0x8000 else imm
                if rs != rt:
                    continue
                full_s = (((x & 0xffff) << 16) + simm) & 0xffffffff
                full_u = ((x & 0xffff) << 16) | imm
                if op in (0x09, 0x08) and (full_s & 0x1fffff) == (target & 0x1fffff):
                    hits.append(b)
                elif op == 0x0d and (full_u & 0x1fffff) == (target & 0x1fffff):
                    hits.append(b)
                elif op in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2b) and (full_s & 0x1fffff) == (target & 0x1fffff):
                    hits.append(b)
    return hits
def func_start(a):
    """Walk back to an addiu sp,sp,-N."""
    b = a
    while b > a - 0x4000:
        x = w(b)
        if (x & 0xffff0000) == 0x27bd0000 and (x & 0x8000):
            return b
        b -= 4
    return None
def callers(target, lo=0x10000, hi=0x79000):
    j = 0x0c000000 | ((target >> 2) & 0x3ffffff)
    return [a for a in range(lo, hi, 4) if w(a) == j]
