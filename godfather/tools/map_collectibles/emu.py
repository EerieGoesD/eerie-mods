"""Tiny PS2 EE (MIPS) interpreter for running game functions on a RAM dump."""
import struct

M64 = (1 << 64) - 1
SENT = 0x0DEAD000


FMAX = struct.unpack("<f", struct.pack("<I", 0x7F7FFFFF))[0]


def fb(bits):
    if bits & 0x7F800000 == 0:          # denormals read as zero on the EE
        return -0.0 if bits >> 31 else 0.0
    return struct.unpack("<f", struct.pack("<I", bits & 0xFFFFFFFF))[0]


def bf(v):
    if v != v:
        v = FMAX
    v = max(-FMAX, min(FMAX, v))
    b = struct.unpack("<I", struct.pack("<f", v))[0]
    return b & 0x80000000 if b & 0x7F800000 == 0 else b


def sx(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


class Emu:
    def __init__(self, ram):
        self.m = bytearray(ram)
        self.spr = bytearray(0x4000)
        self.r = [0] * 32
        self.hi = self.lo = self.hi1 = self.lo1 = 0
        self.f = [0] * 32
        self.fcc = False
        self.acc = 0.0
        self.steps = 0
        self.trace_calls = False
        self.hooks = {}          # address -> python function(emu); returns to ra

    # ---- memory
    def _loc(self, a):
        a &= 0xFFFFFFFF
        if 0x70000000 <= a < 0x70004000:
            return self.spr, a - 0x70000000
        return self.m, a & 0x1FFFFFF

    def rd(self, a, n):
        b, o = self._loc(a)
        return int.from_bytes(b[o:o + n], "little")

    def wr(self, a, n, v):
        b, o = self._loc(a)
        b[o:o + n] = (v & ((1 << (8 * n)) - 1)).to_bytes(n, "little")

    def g(self, i):
        return self.r[i]

    def s(self, i, v):
        if i:
            self.r[i] = v & M64

    def s32(self, i, v):
        self.s(i, sx(v, 32))

    def call(self, fn, args=(), sp=0x01F00000, max_steps=200_000_000):
        for i, v in enumerate(args):
            self.s([4, 5, 6, 7, 8, 9, 10, 11][i], v)
        self.s(29, sp)
        self.s(31, SENT)
        self.run(fn, max_steps)
        return self.r[2]

    def run(self, pc, max_steps):
        npc = pc + 4
        while True:
            if pc == SENT:
                return
            if pc in self.hooks:
                self.hooks[pc](self)
                pc = self.r[31] & 0xFFFFFFFF
                npc = pc + 4
                continue
            self.steps += 1
            if self.steps > max_steps:
                raise RuntimeError("step limit at %x" % pc)
            w = self.rd(pc, 4)
            res = self.step(w, pc, npc)
            if res is None:
                pc, npc = npc, npc + 4
            elif res[0] == "br":          # branch taken: execute delay slot then go
                tgt = res[1]
                dw = self.rd(npc, 4)
                r2 = self.step(dw, npc, npc + 4)
                assert r2 is None, "branch in delay slot at %x" % npc
                pc, npc = tgt, tgt + 4
            elif res[0] == "likely_skip":  # likely not taken: skip delay slot
                pc, npc = npc + 4, npc + 8

    def step(self, w, pc, npc):
        op = w >> 26
        rs = (w >> 21) & 31
        rt = (w >> 16) & 31
        rd = (w >> 11) & 31
        sa = (w >> 6) & 31
        fn = w & 63
        imm = w & 0xFFFF
        simm = sx(imm, 16)
        R = self.r
        if op == 0:
            if fn == 0x00: self.s32(rd, (R[rt] << sa) & 0xFFFFFFFF)
            elif fn == 0x02: self.s32(rd, (R[rt] & 0xFFFFFFFF) >> sa)
            elif fn == 0x03: self.s32(rd, sx(R[rt], 32) >> sa)
            elif fn == 0x04: self.s32(rd, (R[rt] << (R[rs] & 31)) & 0xFFFFFFFF)
            elif fn == 0x06: self.s32(rd, (R[rt] & 0xFFFFFFFF) >> (R[rs] & 31))
            elif fn == 0x07: self.s32(rd, sx(R[rt], 32) >> (R[rs] & 31))
            elif fn == 0x08: return ("br", R[rs] & 0xFFFFFFFF)
            elif fn == 0x09:
                t = R[rs] & 0xFFFFFFFF
                self.s(rd, pc + 8)
                return ("br", t)
            elif fn == 0x0A:
                if R[rt] == 0: self.s(rd, R[rs])
            elif fn == 0x0B:
                if R[rt] != 0: self.s(rd, R[rs])
            elif fn == 0x0F: pass  # sync
            elif fn == 0x10: self.s(rd, self.hi)
            elif fn == 0x11: self.hi = R[rs]
            elif fn == 0x12: self.s(rd, self.lo)
            elif fn == 0x13: self.lo = R[rs]
            elif fn == 0x14: self.s(rd, R[rt] << (R[rs] & 63))
            elif fn == 0x16: self.s(rd, R[rt] >> (R[rs] & 63))
            elif fn == 0x17: self.s(rd, sx(R[rt], 64) >> (R[rs] & 63))
            elif fn in (0x18, 0x19):
                a, b = (sx(R[rs], 32), sx(R[rt], 32)) if fn == 0x18 else (R[rs] & 0xFFFFFFFF, R[rt] & 0xFFFFFFFF)
                p = a * b
                self.lo = sx(p, 32) & M64
                self.hi = sx(p >> 32, 32) & M64
                if rd: self.s(rd, self.lo)
            elif fn in (0x1A, 0x1B):
                if fn == 0x1A:
                    a, b = sx(R[rs], 32), sx(R[rt], 32)
                    if b:
                        q = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
                        self.lo = sx(q, 32) & M64
                        self.hi = sx(a - q * b, 32) & M64
                else:
                    a, b = R[rs] & 0xFFFFFFFF, R[rt] & 0xFFFFFFFF
                    if b:
                        self.lo = sx(a // b, 32) & M64
                        self.hi = sx(a % b, 32) & M64
            elif fn == 0x20 or fn == 0x21: self.s32(rd, R[rs] + R[rt])
            elif fn == 0x22 or fn == 0x23: self.s32(rd, R[rs] - R[rt])
            elif fn == 0x24: self.s(rd, R[rs] & R[rt])
            elif fn == 0x25: self.s(rd, R[rs] | R[rt])
            elif fn == 0x26: self.s(rd, R[rs] ^ R[rt])
            elif fn == 0x27: self.s(rd, ~(R[rs] | R[rt]))
            elif fn == 0x2A: self.s(rd, 1 if sx(R[rs], 64) < sx(R[rt], 64) else 0)
            elif fn == 0x2B: self.s(rd, 1 if R[rs] < R[rt] else 0)
            elif fn in (0x2C, 0x2D): self.s(rd, R[rs] + R[rt])
            elif fn in (0x2E, 0x2F): self.s(rd, R[rs] - R[rt])
            elif fn == 0x38: self.s(rd, R[rt] << sa)
            elif fn == 0x3A: self.s(rd, R[rt] >> sa)
            elif fn == 0x3B: self.s(rd, sx(R[rt], 64) >> sa)
            elif fn == 0x3C: self.s(rd, R[rt] << (sa + 32))
            elif fn == 0x3E: self.s(rd, R[rt] >> (sa + 32))
            elif fn == 0x3F: self.s(rd, sx(R[rt], 64) >> (sa + 32))
            else: raise NotImplementedError("special %x at %x" % (fn, pc))
            return None
        if op == 1:
            v = sx(R[rs], 64)
            cond = {0: v < 0, 1: v >= 0, 2: v < 0, 3: v >= 0, 0x10: v < 0, 0x11: v >= 0}[rt]
            if rt in (0x10, 0x11): self.s(31, pc + 8)
            tgt = npc + (simm << 2)
            if cond: return ("br", tgt)
            if rt in (2, 3): return ("likely_skip",)
            return None
        if op in (2, 3):
            tgt = (npc & 0xF0000000) | ((w & 0x3FFFFFF) << 2)
            if op == 3: self.s(31, pc + 8)
            return ("br", tgt)
        if op in (4, 5, 6, 7, 0x14, 0x15, 0x16, 0x17):
            a, b = sx(R[rs], 64), sx(R[rt], 64)
            base = op & 3
            cond = [a == b, a != b, a <= 0, a > 0][base]
            tgt = npc + (simm << 2)
            if cond: return ("br", tgt)
            if op >= 0x14: return ("likely_skip",)
            return None
        if op == 0x08 or op == 0x09: self.s32(rt, R[rs] + simm); return None
        if op == 0x0A: self.s(rt, 1 if sx(R[rs], 64) < simm else 0); return None
        if op == 0x0B: self.s(rt, 1 if R[rs] < (simm & M64) else 0); return None
        if op == 0x0C: self.s(rt, R[rs] & imm); return None
        if op == 0x0D: self.s(rt, R[rs] | imm); return None
        if op == 0x0E: self.s(rt, R[rs] ^ imm); return None
        if op == 0x0F: self.s32(rt, imm << 16); return None
        if op in (0x18, 0x19): self.s(rt, R[rs] + simm); return None
        if op == 0x1C:  # MMI
            if fn == 0x18 or fn == 0x19:
                a, b = (sx(R[rs], 32), sx(R[rt], 32)) if fn == 0x18 else (R[rs] & 0xFFFFFFFF, R[rt] & 0xFFFFFFFF)
                p = a * b
                self.lo1 = sx(p, 32) & M64
                self.hi1 = sx(p >> 32, 32) & M64
                if rd: self.s(rd, self.lo1)
            elif fn == 0x10: self.s(rd, self.hi1)
            elif fn == 0x12: self.s(rd, self.lo1)
            elif fn in (0x1A, 0x1B):
                a, b = (sx(R[rs], 32), sx(R[rt], 32)) if fn == 0x1A else (R[rs] & 0xFFFFFFFF, R[rt] & 0xFFFFFFFF)
                if b:
                    q = int(a / b)
                    self.lo1 = sx(q, 32) & M64
                    self.hi1 = sx(a - q * b, 32) & M64
            else: raise NotImplementedError("mmi %x at %x" % (fn, pc))
            return None
        if op == 0x11:
            return self.cop1(w, pc, npc)
        ea = (R[rs] + simm) & 0xFFFFFFFF
        if op == 0x20: self.s(rt, sx(self.rd(ea, 1), 8)); return None
        if op == 0x21: self.s(rt, sx(self.rd(ea, 2), 16)); return None
        if op == 0x23: self.s(rt, sx(self.rd(ea, 4), 32)); return None
        if op == 0x24: self.s(rt, self.rd(ea, 1)); return None
        if op == 0x25: self.s(rt, self.rd(ea, 2)); return None
        if op == 0x27: self.s(rt, self.rd(ea, 4)); return None
        if op == 0x37: self.s(rt, self.rd(ea, 8)); return None
        if op == 0x1E: self.s(rt, self.rd(ea & ~15, 8)); return None   # lq (low 64 only)
        if op == 0x28: self.wr(ea, 1, R[rt]); return None
        if op == 0x29: self.wr(ea, 2, R[rt]); return None
        if op == 0x2B: self.wr(ea, 4, R[rt]); return None
        if op == 0x3F: self.wr(ea, 8, R[rt]); return None
        if op == 0x1F: self.wr(ea & ~15, 16, R[rt]); return None      # sq
        if op == 0x31: self.f[rt] = self.rd(ea, 4); return None        # lwc1
        if op == 0x39: self.wr(ea, 4, self.f[rt]); return None         # swc1
        if op in (0x1A, 0x1B, 0x2C, 0x2D):                             # ldl, ldr, sdl, sdr
            al, k = ea & ~7, ea & 7
            mem = self.rd(al, 8)
            v = R[rt]
            if op == 0x1B:
                sh = 8 * k
                self.s(rt, (v & ~(M64 >> sh) & M64) | (mem >> sh))
            elif op == 0x1A:
                sh = 8 * (7 - k)
                self.s(rt, (v & ((1 << sh) - 1)) | ((mem << sh) & M64))
            elif op == 0x2D:
                sh = 8 * k
                self.wr(al, 8, (mem & ~((M64 << sh) & M64)) | ((v << sh) & M64))
            else:
                sh = 8 * (7 - k)
                self.wr(al, 8, (mem & ~(M64 >> sh) & M64) | (v >> sh))
            return None
        if op == 0x2F: return None                                     # cache
        if op == 0x33: return None                                     # pref
        raise NotImplementedError("op %x at %x (%08x)" % (op, pc, w))

    def cop1(self, w, pc, npc):
        rs = (w >> 21) & 31
        rt = (w >> 16) & 31
        fs = (w >> 11) & 31
        fd = (w >> 6) & 31
        fn = w & 63
        F = self.f
        if rs == 0: self.s32(rt, F[fs]); return None
        if rs == 4: F[fs] = self.r[rt] & 0xFFFFFFFF; return None
        if rs == 2: self.s(rt, 0); return None          # cfc1
        if rs == 6: return None                          # ctc1
        if rs == 8:
            cond = self.fcc if rt & 1 else not self.fcc
            if cond: return ("br", npc + (sx(w & 0xFFFF, 16) << 2))
            if rt & 2: return ("likely_skip",)
            return None
        if rs == 0x14 and fn == 0x20:
            F[fd] = bf(float(sx(F[fs], 32))); return None
        if rs != 0x10:
            raise NotImplementedError("cop1 %08x at %x" % (w, pc))
        a, b = fb(F[fs]), fb(F[rt])
        if fn == 0: F[fd] = bf(a + b)
        elif fn == 1: F[fd] = bf(a - b)
        elif fn == 2: F[fd] = bf(a * b)
        elif fn == 3: F[fd] = bf(a / b) if b else (bf(FMAX) ^ ((F[fs] ^ F[rt]) & 0x80000000))
        elif fn == 4: F[fd] = bf(abs(b) ** 0.5)
        elif fn == 5: F[fd] = F[fs] & 0x7FFFFFFF
        elif fn == 6: F[fd] = F[fs]
        elif fn == 7: F[fd] = F[fs] ^ 0x80000000
        elif fn == 0x24: F[fd] = sx(int(a), 32) & 0xFFFFFFFF if abs(a) < 2 ** 31 else (0x7FFFFFFF if a > 0 else 0x80000000)
        elif fn == 0x16: F[fd] = bf(a / (abs(b) ** 0.5)) if b else bf(FMAX)   # rsqrt.s
        elif fn == 0x18: self.acc = fb(bf(a + b))                              # adda.s
        elif fn == 0x1A: self.acc = fb(bf(a * b))                              # mula.s
        elif fn == 0x1C: F[fd] = bf(self.acc + a * b)                          # madd.s
        elif fn == 0x1D: F[fd] = bf(self.acc - a * b)                          # msub.s
        elif fn == 0x1E: self.acc = fb(bf(self.acc + a * b))                   # madda.s
        elif fn == 0x1F: self.acc = fb(bf(self.acc - a * b))                   # msuba.s
        elif fn == 0x28: F[fd] = bf(max(a, b))
        elif fn == 0x29: F[fd] = bf(min(a, b))
        elif fn == 0x32: self.fcc = a == b
        elif fn == 0x34: self.fcc = a < b
        elif fn == 0x36: self.fcc = a <= b
        else: raise NotImplementedError("cop1 %08x at %x" % (w, pc))
        return None
