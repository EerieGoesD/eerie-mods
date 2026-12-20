# Test copy only: user's save block with every area's flags (0x100 and up) set, story flags as the user's (U) or all
# set (S); log every area's numbers (alloclog) to survey_all<U|S>.json.
import sys, json, time, struct
from gdb import GDB
from alloclog import run
mode = sys.argv[1]
blk = bytearray(open('st/deck_hedwig.bin', 'rb').read()[0x81184:0x81184 + 0x1800])
blk[0x14F5 + 32:0x14F5 + 2520 // 8] = b'\xff' * (2520 // 8 - 32)       # flags 256-2519 (the table at 0x8006AC7C ends at 2520)
if mode == 'S': blk[0x14F5:0x14F5 + 32] = b'\xff' * 32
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
    json.dump(out, open('survey_all%s.json' % mode, 'w'))
