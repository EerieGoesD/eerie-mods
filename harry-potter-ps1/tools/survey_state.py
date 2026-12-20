# Test copy only: put the user's save block in, set story flags 0-255 all on (S) or all off (C), log every area's
# flag numbers (alloclog) and save them to survey_<S|C>.json.
import sys, json, time
from gdb import GDB
from alloclog import run
mode = sys.argv[1]
u = open('st/deck_hedwig.bin', 'rb').read()[0x81184:0x81184 + 0x1800]
blk = bytearray(u)
blk[0x14F5:0x14F5 + 32] = (b'\xff' if mode == 'S' else b'\x00') * 32
maps = [(1,1),(3,8),(1,2),(1,3),(1,4),(8,3),(1,5),(1,8),(1,9),(2,1),(3,3),(2,2),(8,2),(2,3),(2,5),(2,6),(3,1),(3,2),(8,1),(4,1),(8,4),(4,2),(4,4),(7,1),(6,5),(4,8),(4,9),(4,3)]
out = {}
for l, m in maps:
    g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, bytes(blk)); g.cont(); g.s.close(); time.sleep(0.5)
    try:
        name, log = run(l, m)
        out['L%dM%d' % (l, m)] = log
        print(name.decode(), len(log), flush=True)
    except Exception as e:
        print('L%dM%d failed' % (l, m), e, flush=True)
    json.dump(out, open('survey_%s.json' % mode, 'w'))
