# Test copy only: load an area with the user's save block, move Harry next to a spot, screenshot it.
import sys, time, struct, subprocess
from gdb import GDB
from alloclog import run
u = open(sys.argv[1], 'rb').read()[0x81184:0x81184 + 0x1800]
l, m = map(int, sys.argv[2].split(','))
g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, u); g.cont(); g.s.close(); time.sleep(0.5)
name, log = run(l, m)
time.sleep(4)
g = GDB(timeout=30); g.cmd('?'); ram = g.read(0x80000000, 0x200000)
open('tele.bin', 'wb').write(ram)
out = subprocess.run([sys.executable, 'objs.py', 'tele.bin'], capture_output=True, text=True).stdout
harry = int([ln for ln in out.splitlines() if 'HarryPotter' in ln][0].split()[1], 16) | 0x80000000
for ln in out.splitlines():
    if 'Hub1Item' in ln or 'ChocolateFrog' in ln:
        o = int(ln.split()[1], 16)
        print(ln.strip(), 'xyz', struct.unpack_from('<iii', ram, o + 0x34))
print('harry xyz', struct.unpack_from('<iii', ram, (harry & 0x1fffff) + 0x34))
x, y, z = map(int, sys.argv[3].split(','))
g.write(harry + 0x34, struct.pack('<iii', x, y, z))
g.cont(); g.s.close()
