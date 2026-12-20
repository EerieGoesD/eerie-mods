# Test copy only: put the user's current save block in, load an area, log its flag numbers, then list which beans
# and frogs are still standing in the area a few seconds later (what the user would see on walking in).
import sys, time, struct, subprocess
from gdb import GDB
from alloclog import run
u = open(sys.argv[1], 'rb').read()[0x81184:0x81184 + 0x1800]
for spec in sys.argv[2:]:
    l, m = map(int, spec.split(','))
    g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, u); g.cont(); g.s.close(); time.sleep(0.5)
    name, log = run(l, m)
    print(name.decode(), 'numbers:', [(f, s, x, z) for f, s, x, z in log if s in ('Hub1Item', 'Hub2Item', 'ChocolateFrog')])
    time.sleep(4)
    g = GDB(timeout=30); g.cmd('?'); ram = g.read(0x80000000, 0x200000); g.cont(); g.s.close()
    open('visit_L%dM%d.bin' % (l, m), 'wb').write(ram)
    out = subprocess.run([sys.executable, 'objs.py', 'visit_L%dM%d.bin' % (l, m)], capture_output=True, text=True).stdout
    live = [ln.strip() for ln in out.splitlines() if 'Hub1Item' in ln or 'Hub2Item' in ln or 'ChocolateFrog' in ln]
    print('  standing now:', len(live)); [print('   ', x) for x in live]
