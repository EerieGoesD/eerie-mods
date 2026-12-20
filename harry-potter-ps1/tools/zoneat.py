# Test copy only: put Harry (object address given) on each spot in turn and read his +0x150..+0x158 and +0xF4.
import sys, time, struct
from gdb import GDB
def zone_at(H, p, wait=1.5):
    g = GDB(timeout=30); g.cmd('?'); g.write(H + 0x34, struct.pack('<iii', *p)); g.cont(); g.s.close(); time.sleep(wait)
    g = GDB(timeout=30); g.cmd('?'); b = g.read(H, 0x160); g.cont(); g.s.close()
    return struct.unpack_from('<iii', b, 0x34), b[0x156], b[0x157], struct.unpack_from('<H', b, 0xf4)[0]
if __name__ == '__main__':
    H = int(sys.argv[1], 16)
    for p in sys.argv[2:]:
        print(p, zone_at(H, tuple(map(int, p.split(',')))))
