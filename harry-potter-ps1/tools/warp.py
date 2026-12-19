# Test copy only: ask the game to load T1L<lvl>M<map> the way its changelevel script command (0x172) does.
import sys, time, struct
from gdb import GDB
B = 0x80081184
def warp(lvl, mp, wait=12):
    g = GDB(timeout=30); g.cmd('?')
    g.write(B + 0x1281, bytes([1, lvl, 0]))
    g.write(B + 0x1284, struct.pack('<H', mp))
    g.w32(0x80078ac0, 7)
    # what 0x8002A2C8(1) sets up: the fade-out that ends in the level load
    g.w32(0x800789b0, 0x8002879c); g.w32(0x800775dc + 0xbdc, 0); g.w32(0x800775dc + 0xbe0, 0x20); g.w32(0x800775dc + 0xbd8, 0)
    g.cont(); g.s.close()
    time.sleep(wait)
    g = GDB(timeout=30); g.cmd('?')
    name = g.read(0x80079148, 16).split(b'\0')[0]
    ram = g.read(0x80000000, 0x200000)
    g.cont(); g.s.close()
    return name, ram
if __name__ == '__main__':
    l, m = int(sys.argv[1]), int(sys.argv[2])
    name, ram = warp(l, m)
    print(name)
    open('st_L%dM%d.bin' % (l, m), 'wb').write(ram)
