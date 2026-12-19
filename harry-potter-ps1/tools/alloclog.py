# Test copy only: load an area with breakpoints where an object first gets its own save flag
# (0x80037EC4 and 0x80037F70: s0 = object, v0 = flag) and log every allocation: flag, strat, x, z.
import sys, time, struct, re, bisect, json
from gdb import GDB
B = 0x80081184
BPS = tuple(int(a, 16) for a in __import__("os").environ.get("BPS", "80037ec4,80037f70").split(","))
def run(lvl, mp, quiet=6.0, limit=120.0):
    g = GDB(timeout=30); g.cmd('?')
    names = None
    for b in BPS: assert g.bp(b) == 'OK'
    g.write(B + 0x1281, bytes([1, lvl, 0])); g.write(B + 0x1284, struct.pack('<H', mp)); g.w32(0x80078ac0, 7)
    g.w32(0x800789b0, 0x8002879c); g.w32(0x800775dc + 0xbdc, 0); g.w32(0x800775dc + 0xbe0, 0x20); g.w32(0x800775dc + 0xbd8, 0)
    g.cont()
    log = []; t0 = time.time()
    while time.time() - t0 < limit:
        try:
            g.wait_stop(timeout=quiet if log else 40)
        except Exception:
            break
        r = g.regs(); obj = r[16]; flag = r[2] & 0xffff
        pc = g.r32(obj); x, z = struct.unpack('<i', g.read(obj + 0x34, 4))[0], struct.unpack('<i', g.read(obj + 0x3c, 4))[0]
        log.append((flag, pc & 0x1fffff, x, z))
        g.cont()
    g.s.settimeout(30)
    try: g.interrupt()
    except Exception: pass
    for b in BPS: g.bp(b, False)
    name = g.read(0x80079148, 16).split(b'\0')[0]
    ram = g.read(0x80000000, 0x200000)
    g.cont(); g.s.close()
    names = [(m.start(), m.group(1).decode()) for m in re.finditer(rb'([A-Z][A-Za-z0-9_]{2,})\x00(?:\xcd){0,3}', ram)]
    pos = [p for p, n in names]
    so = lambda pc: names[bisect.bisect_right(pos, pc) - 1][1]
    return name, [(f, so(pc), x, z) for f, pc, x, z in log]
if __name__ == '__main__':
    out = {}
    for spec in sys.argv[1:]:
        l, m = map(int, spec.split(','))
        name, log = run(l, m)
        out['L%dM%d' % (l, m)] = log
        print(name.decode(), len(log), flush=True)
        for f, s, x, z in log: print('   ', f, s, x, z)
    json.dump(out, open(__import__('os').environ.get('OUTP', 'alloc') + '_%s.json' % '_'.join(a.replace(',', '') for a in sys.argv[1:]), 'w'))
