# Minimal GDB remote client for DuckStation's GDB server: read/write RAM, pause, continue, breakpoints, registers.
import socket, time, struct
class GDB:
    def __init__(self, host='127.0.0.1', port=2345, timeout=10):
        self.s = socket.create_connection((host, port), timeout=timeout)
        self.s.settimeout(timeout)
        self.buf = b''
        self.noack = False
    def _send(self, data):
        cs = sum(data.encode()) & 0xff
        self.s.sendall(('$%s#%02x' % (data, cs)).encode())
    def _recv_packet(self, timeout=None):
        if timeout is not None:
            self.s.settimeout(timeout)
        while True:
            i = self.buf.find(b'$')
            if i >= 0:
                j = self.buf.find(b'#', i)
                if j >= 0 and len(self.buf) >= j + 3:
                    pkt = self.buf[i + 1:j].decode('latin1')
                    self.buf = self.buf[j + 3:]
                    self.s.sendall(b'+')
                    return pkt
            chunk = self.s.recv(65536)
            if not chunk:
                raise EOFError('gdb closed')
            self.buf += chunk
    def cmd(self, data, timeout=None):
        self._send(data)
        return self._recv_packet(timeout)
    def interrupt(self):
        self.s.sendall(b'\x03')
        return self._recv_packet()
    def cont(self):
        self._send('c')
    def wait_stop(self, timeout=None):
        return self._recv_packet(timeout)
    def read(self, addr, n):
        out = b''
        while n > 0:
            k = min(n, 0x800)
            r = self.cmd('m%x,%x' % (addr, k))
            if r.startswith('E'):
                raise IOError('read %x: %s' % (addr, r))
            out += bytes.fromhex(r)
            addr += k; n -= k
        return out
    def write(self, addr, data):
        while data:
            k = data[:0x400]
            r = self.cmd('M%x,%x:%s' % (addr, len(k), k.hex()))
            if r != 'OK':
                raise IOError('write %x: %s' % (addr, r))
            addr += len(k); data = data[len(k):]
    def w32(self, addr, v):
        self.write(addr, struct.pack('<I', v & 0xffffffff))
    def r32(self, addr):
        return struct.unpack('<I', self.read(addr, 4))[0]
    def regs(self):
        r = self.cmd('g')
        return [struct.unpack('<I', bytes.fromhex(r[i:i + 8]))[0] for i in range(0, min(len(r), 38 * 8), 8)]
    def setreg(self, n, v):
        return self.cmd('P%x=%s' % (n, struct.pack('<I', v & 0xffffffff).hex()))
    def bp(self, addr, on=True):
        return self.cmd('%s0,%x,4' % ('Z' if on else 'z', addr))
