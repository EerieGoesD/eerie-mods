# Test copy only: with a save block from a RAM dump of the user's game, load an area, stand Harry on a spot, pause,
# open Collection and screenshot every page; then work out what the screen should say (coll/expect_rooms.py) from
# the test copy's memory at that moment.
#   python colltest.py <dump.bin> <level>,<map> <x>,<y>,<z> <tag> [pages]
import sys, time, struct, subprocess, os
from gdb import GDB
from warp import warp
from press import press
from roomshots import cap
S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(S, 'collection'))
from expect_rooms import screen
from build import PAGE
dump, spec, pos, tag = sys.argv[1:5]
pages = int(sys.argv[5]) if len(sys.argv) > 5 else 1
save = open(dump, 'rb').read()[0x81184:0x81184 + 0x1800]
l, m = map(int, spec.split(','))
g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, save); g.cont(); g.s.close(); time.sleep(0.3)
warp(l, m, wait=10); time.sleep(1)
x, y, z = map(int, pos.split(','))
g = GDB(timeout=30); g.cmd('?'); H = g.r32(0x80078a14) | 0x80000000
g.write(H + 0x34, struct.pack('<iii', x, y, z)); g.cont(); g.s.close()
time.sleep(2.5)
press('start'); time.sleep(1.5)
g = GDB(timeout=30); g.cmd('?')
g.write(0x8007C6A0, bytes([9])); g.write(PAGE, bytes([0]))
ram = g.read(0x80000000, 0x200000)
g.cont(); g.s.close()
time.sleep(1)
lines, tot, loc, name = screen(ram)
print(name, 'Current Location should be:', loc, '| Total Left', tot, '| lines', len(lines))
for p in range(pages):
    out = os.path.join(S, 'coll_%s_p%d.png' % (tag, p + 1))
    cap(out); print(out)
    if p + 1 < pages:
        press('right'); time.sleep(0.8)
