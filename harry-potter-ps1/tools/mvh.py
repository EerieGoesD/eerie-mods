# Test copy only: move Harry to x,y,z (his object, from objs.py: this one is Flipendo Lesson's) and read where
# the game puts him (it drops him to the floor). Used with tele.py for screenshots of a spot.
import sys, struct, time
from gdb import GDB
H = 0x8019b7b8
g = GDB(timeout=30); g.cmd('?')
print('before', struct.unpack('<iii', g.read(H + 0x34, 12)))
g.write(H + 0x34, struct.pack('<iii', *map(int, sys.argv[1].split(','))))
g.cont(); g.s.close(); time.sleep(3)
g = GDB(timeout=30); g.cmd('?'); print('after', struct.unpack('<iii', g.read(H + 0x34, 12))); g.cont(); g.s.close()
