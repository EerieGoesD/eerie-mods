# Test copy only: make the game see one button press for one frame (bp where it stores the pressed-buttons word).
import sys, time
from gdb import GDB
NAMES = {'up': 0x10, 'down': 0x40, 'left': 0x80, 'right': 0x20, 'cross': 0x4000, 'triangle': 0x1000,
         'circle': 0x2000, 'square': 0x8000, 'start': 0x8, 'select': 0x1}
def press(btn):
    g = GDB(timeout=30); g.cmd('?')
    # start, and the Options screen, read a second pressed word (0x78E1C); 'cross2' etc. press through that word
    # 'cross_r' = a button let go (the released word 0x78DE8, stored from v1 at 0x13a88; Options' Exit uses it)
    second = btn == 'start' or btn.endswith('2')
    release = btn.endswith('_r')
    btn = btn.rstrip('2').replace('_r', '')
    at = 0x80013a88 if release else 0x80013a30 if second else 0x80013a7c
    assert g.bp(at) == 'OK'
    g.cont(); g.wait_stop(timeout=10)
    g.bp(at, False)
    g.setreg(3 if release else 2, NAMES.get(btn, btn) if isinstance(btn, str) else btn)
    g.cont(); g.s.close()
if __name__ == '__main__':
    for b in sys.argv[1:]:
        press(b); time.sleep(0.5)
