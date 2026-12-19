# PS1 (R3000) front end for asm.py: pseudo-ops, and checks that PS1 hardware needs and asm.py does not do.
#  - a loaded register is not ready for the next instruction (load delay slot): the next instruction may not read it
#  - no jump or branch inside a delay slot
#  - after mfhi/mflo, the next two instructions may not be mult/div
import re
from asm import assemble as _assemble, REG

_JUMPS = ('j', 'jal', 'jr', 'jalr', 'beq', 'bne', 'beqz', 'bnez', 'b', 'bltz', 'bgez', 'blez', 'bgtz')

def _expand(src):
    out = []
    prev = None
    for raw in src.splitlines():
        s = raw.split(';')[0].strip()
        if not s:
            continue
        if s.endswith(':'):
            out.append(s); continue
        parts = s.split(None, 1); op = parts[0]
        args = [a.strip() for a in parts[1].split(',')] if len(parts) > 1 else []
        n0 = len(out)
        in_slot = prev in _JUMPS
        prev = op
        if op == 'move':
            out.append('addu %s, %s, zero' % (args[0], args[1]))
        elif op == 'li':
            v = int(args[1], 0)
            if -0x8000 <= v < 0x8000:
                out.append('addiu %s, zero, %d' % (args[0], v))
            elif 0 <= v < 0x10000:
                out.append('ori %s, zero, %d' % (args[0], v))
            else:
                out.append('lui %s, %d' % (args[0], (v >> 16) & 0xffff))
                if v & 0xffff:
                    out.append('ori %s, %s, %d' % (args[0], args[0], v & 0xffff))
        elif op == 'la':                     # address of a label or constant, two words always
            out.append('lui %s, hi(%s)' % (args[0], args[1]))
            out.append('addiu %s, %s, lo(%s)' % (args[0], args[0], args[1]))
        elif op == 'beqz':
            out.append('beq %s, zero, %s' % (args[0], args[1]))
        elif op == 'bnez':
            out.append('bne %s, zero, %s' % (args[0], args[1]))
        elif op == 'b':
            out.append('beq zero, zero, %s' % args[0])
        else:
            out.append(s)
        if in_slot and len(out) - n0 > 1:
            raise ValueError('two-word pseudo-op in a delay slot: ' + s)
    return '\n'.join(out)

def _fields(w):
    op = w >> 26; rs = (w >> 21) & 31; rt = (w >> 16) & 31; rd = (w >> 11) & 31; fn = w & 63
    return op, rs, rt, rd, fn

def _reads(w):
    op, rs, rt, rd, fn = _fields(w)
    if w == 0:
        return set()
    if op == 0:
        if fn in (0, 2, 3):           # sll srl sra
            return {rt}
        if fn in (8, 9):              # jr jalr
            return {rs}
        if fn in (0x10, 0x12):        # mfhi mflo
            return set()
        return {rs, rt}
    if op in (2, 3, 0x0f):            # j jal lui
        return set()
    if op in (4, 5):                  # beq bne
        return {rs, rt}
    if op in (1, 6, 7):               # bltz/bgez blez bgtz
        return {rs}
    if 0x28 <= op <= 0x2e:            # stores
        return {rs, rt}
    return {rs}                       # immediates and loads

def _is_load(w):
    return 0x20 <= (w >> 26) <= 0x26

def _is_jump(w):
    op, rs, rt, rd, fn = _fields(w)
    return op in (1, 2, 3, 4, 5, 6, 7) or (op == 0 and fn in (8, 9))

def _is_muldiv(w):
    op, rs, rt, rd, fn = _fields(w)
    return op == 0 and fn in (0x18, 0x19, 0x1a, 0x1b)

def _is_mfhilo(w):
    op, rs, rt, rd, fn = _fields(w)
    return op == 0 and fn in (0x10, 0x12)

def assemble(base, src):
    src = _expand(src)
    # asm.py's mult/multu are EE three-operand forms: give the R3000 ones here
    lines = []
    for s in src.splitlines():
        m = re.fullmatch(r'(multu?)\s+(\w+),\s*(\w+)', s)
        if m:
            fn = 0x19 if m.group(1) == 'multu' else 0x18
            lines.append('.word %d' % ((REG[m.group(2)] << 21) | (REG[m.group(3)] << 16) | fn))
        else:
            lines.append(s)
    words, labels = _assemble(base, '\n'.join(lines))
    addrs = sorted(words)
    code_end = labels.get('CODE_END', max(addrs) + 4)     # words after CODE_END are data
    for i, a in enumerate(addrs[:-1]):
        if a + 4 >= code_end:
            break
        w, nxt = words[a], words.get(a + 4)
        if nxt is None:
            continue
        if _is_load(w):
            rt = (w >> 16) & 31
            if rt and rt in _reads(nxt):
                raise ValueError('load delay: %08x uses r%d loaded at %08x' % (a + 4, rt, a))
        if _is_jump(w) and _is_jump(nxt):
            raise ValueError('jump in delay slot at %08x' % (a + 4))
        if _is_mfhilo(w):
            for k in (4, 8):
                if a + k in words and _is_muldiv(words[a + k]):
                    raise ValueError('mult/div too soon after mfhi/mflo at %08x' % (a + k))
    return words, labels
