# Test copy only: for every room of the item areas, load the area (warp), put Harry in the middle of each room in
# turn, screenshot. Rooms already shot are skipped; the area is loaded again before each room ("once": load it once per area; "two": stand on the
# spot farthest from the walls, room_spots2.json).
import json, time, struct, subprocess, sys, os
from gdb import GDB
from warp import warp
S = os.path.dirname(os.path.abspath(__file__))
PID = open(os.path.join(S, 'ds_pid.txt')).read().strip()
SAVE = open(os.path.join(S, 'deck_after3.bin'), 'rb').read()[0x81184:0x81184 + 0x1800]
def cap(path):
    subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', os.path.join(S, 'capwin.ps1'), '-ProcId', PID, '-Out', path], capture_output=True)
def load(l, mp):
    g = GDB(timeout=30); g.cmd('?'); g.write(0x80081184, SAVE); g.cont(); g.s.close(); time.sleep(0.3)
    return warp(l, mp, wait=10)
def put(x, y, z):
    g = GDB(timeout=30); g.cmd('?'); H = g.r32(0x80078a14) | 0x80000000
    g.write(H + 0x34, struct.pack('<iii', x, y, z)); g.cont(); g.s.close()
if __name__ == '__main__':
    rooms = json.load(open('rooms_merged.json'))
    args = sys.argv[1:]
    reload = 'once' not in args
    only = [a for a in args if a != 'once']
    spots = json.load(open('room_spots2.json' if 'two' in args else 'room_spots.json'))
    only = [a for a in only if a != 'two']
    for m, rs in rooms.items():
        if only and not any(m == o or o.startswith(m + '_') for o in only): continue
        l, mp = int(m[1]), int(m[3])
        loaded = False
        for k, r in enumerate(rs):
            key = '%s_r%02d' % (m, k)
            out = os.path.join(S, 'shots', key + ('b' if 'two' in args else '') + '.png')
            if only and m not in only and key not in only: continue
            if os.path.exists(out) and key not in only: continue
            if reload or not loaded:
                name, ram = load(l, mp); loaded = True; time.sleep(1)
            x, h, z = spots[m][k]
            put(x, h + 300, z); time.sleep(2.5); cap(out)
            print(key, r['cells'], (x, h, z), flush=True)
