# Strat bytecode lister: word = (arg<<16)|op; op>=0x45 -> table 0x6b0d0, else 0x6b7e0
import struct, sys
R = open('ram1.bin', 'rb').read()[:0x200000]
def w(a): return struct.unpack_from('<I', R, a)[0]
KNOWN = {0x45: 'pushw', 0x44: 'pushs', 0x07: 'pushvar', 0x0b: 'pushmyvaraddr', 0x173: 'getbytevar', 0x174: 'getflag',
         0x175: 'setbytevar', 0x176: 'setflag', 0x1b7: 'getmybytevar', 0x1b8: 'setmybytevar', 0x1b9: 'getmyflag', 0x1ba: 'setmyflag'}
def handler(op):
    return w(0x6b7e0 + op * 4) if op < 0x45 else w(0x6b0d0 + (op - 0x45) * 4)
def lst(blob, base, start, end):
    a = start
    while a < end:
        v = struct.unpack_from('<I', blob, a - base)[0]
        op, arg = v & 0xffff, struct.unpack('<h', struct.pack('<H', v >> 16))[0]
        extra = ''
        if op == 0x45:
            nv = struct.unpack_from('<i', blob, a - base + 4)[0]
            extra = ' %d (%.3f)' % (nv, nv / 4096)
            print('%06x: %-14s%s' % (a, KNOWN.get(op, 'op%x' % op), extra))
            a += 8; continue
        h = handler(op) if op < 0x400 else 0
        print('%06x: %08x %-14s arg %6d  h %06x' % (a, v, KNOWN.get(op, 'op%x' % op), arg, h & 0x1fffff))
        a += 4
if __name__ == '__main__':
    s, e = int(sys.argv[1], 16), int(sys.argv[2], 16)
    lst(R, 0, s, e)
