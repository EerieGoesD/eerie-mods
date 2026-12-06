"""Builds the [Real Names] pnach section for PES5 PAL (SLES-53544) from a RAM dump.

Every rename is a guarded group: an E-code checks one halfword of the fake text and, only while
it is still there, writes the real text. Once written (or if the user edits the name), the guard
stops matching and the game's data is left alone.
"""
import json, re, struct, sys

RAM = sys.argv[1] if len(sys.argv) > 1 else 'ram_oc1.bin'
d = open(RAM, 'rb').read()
new = bytearray(d)
groups = []          # (label, guard_addr, [ranges])
warn = []

PLAYER_DB_REF = 0x18309a0      # a known record (Roquel); records are 124 bytes
TEAM_TABLE = 0x18e10bc         # 140-byte club records
STADIUMS = 0x181f2c8           # 61-byte stadium names
ALT = 0x1979f7a                # 128-byte real/fake alternate-name records
ALT_COUNT = 207
STRINGS = 0xF2000              # new competition texts (patch data)


def put(addr, data):
    new[addr:addr + len(data)] = data


def field(text, size, enc='ascii'):
    b = text.encode(enc)
    assert len(b) < size, (text, size)
    return b + b'\0' * (size - len(b))


def u16(text, size):
    b = text.encode('utf-16-le')
    assert len(b) + 2 <= size, (text, size)
    return b + b'\0' * (size - len(b))


def add_group(label, ranges, guard_range=None):
    """ranges: [(start, end)] that changed; guard taken from guard_range (default first range)."""
    gs, ge = guard_range or ranges[0]
    hw = lambda a: struct.unpack_from('<H', d, a)[0]
    diff = [a for a in range(gs & ~1, ge, 2) if d[a:a + 2] != new[a:a + 2] and hw(a)]
    if not diff:
        warn.append('no change: ' + label)
        return
    g1 = diff[0]
    other = [a for a in diff[1:]] or [a for a in range(gs & ~1, ge, 2) if a != g1 and hw(a)]
    assert other, label
    groups.append((label, g1, other[-1], ranges))


# ---------- players in the main database ----------
def despace(s):
    if len(s) > 2 and all(c == ' ' for c in s[1::3]) and all(c == ' ' for c in s[2::3]):
        return s[0::3]
    if len(s) > 1 and all(c == ' ' for c in s[1::2]):
        return s.replace('   ', '\0').replace(' ', '').replace('\0', ' ')
    return s


def spaced(s):
    if len(s) <= 5:
        out = '  '.join(s)
    elif len(s) <= 8:
        out = ' '.join(s)
    else:
        out = s
    return out if len(out) <= 15 else s


def shirt_for(fake, real, fake_shirt):
    base, F, R = despace(fake_shirt), fake.upper(), real.upper()
    if base == F:
        t = R
    elif base == F.split()[-1]:
        t = R.split()[-1]
    elif base == F.split()[0]:
        t = R.split()[0]
    elif base == F[0] + '. ' + F.split()[-1]:
        t = R[0] + '. ' + R.split()[-1]
    else:
        warn.append('shirt fallback %s %r' % (fake, fake_shirt))
        t = R
    assert len(t) <= 15, t
    return spaced(t)


def find_player(fake):
    pat = fake.encode('utf-16-le') + b'\0\0'
    hits = [m.start() for m in re.finditer(re.escape(pat), d)
            if 0x1800000 <= m.start() < 0x1900000 and (m.start() - PLAYER_DB_REF) % 124 == 0]
    return hits


GAME_SPELLING = {'V.Blockoost': 'V. Blockoost', 'Carl-Andeson': 'Carl Andeson', 'Farry-Tikki': 'Farry Tikki',
                 'Imgham-Torhan': 'Imgham Torhan', 'Serser-Alci': 'Serser Alci', 'Emi-Beltok': 'Emi Beltok',
                 'Ciiyanu': 'Ciyanu', 'Revan': 'Revant'}
alt_fakes = set()
for i in range(ALT_COUNT):
    a = ALT + 128 * i
    alt_fakes.add(d[a + 46:a + 92].decode('utf-16-le').split('\0')[0])

player_rows = [l.split('|') for l in open('names/players.txt').read().splitlines() if l and not l.startswith('#')]
report = []
for fake, real in player_rows:
    g = GAME_SPELLING.get(fake, fake)
    if g in alt_fakes:
        report.append(('alt', g, real))
        continue
    hits = find_player(g)
    if len(hits) != 1:
        warn.append('player not found: %s' % g)
        continue
    a = hits[0]
    fs = d[a + 32:a + 48].split(b'\0')[0].decode()
    sh = shirt_for(g, real, fs)
    put(a, u16(real, 32))
    put(a + 32, field(sh, 16))
    add_group('player %s -> %s (%s)' % (g, real, sh), [(a, a + 48)])
    report.append(('db', g, real, sh))

# ---------- alternate names: the game's own real name replaces the fake one ----------
for i in range(ALT_COUNT):
    a = ALT + 128 * i
    real_name, fake_name = d[a:a + 46], d[a + 46:a + 92]
    real_sh, fake_sh = d[a + 92:a + 108], d[a + 108:a + 124]
    put(a + 46, real_name)
    put(a + 108, real_sh)
    rn = real_name.decode('utf-16-le').split('\0')[0]
    fn = fake_name.decode('utf-16-le').split('\0')[0]
    add_group('alt %s -> %s' % (fn, rn), [(a + 46, a + 92), (a + 108, a + 124)])

# ---------- clubs ----------
club_rows = [l.split('|') for l in open('names/clubs.txt').read().splitlines() if l and not l.startswith('#')]
clubs = {}
for i in range(138):
    a = TEAM_TABLE + 140 * i
    clubs[d[a:a + 49].split(b'\0')[0].decode()] = a
for row in club_rows:
    fake, real = row[0], row[1]
    abbr = row[2] if len(row) > 2 else None
    if fake not in clubs:
        warn.append('club not found: ' + fake)
        continue
    a = clubs[fake]
    put(a, field(real, 49))
    put(a + 49, field(real, 24))
    if abbr:
        put(a + 73, field(abbr, 4))
        put(a + 77, field(abbr, 4))
    new[a + 110] = 1   # 'name edited' flag: without it the game shows its built-in fake name
    add_group('club %s -> %s %s' % (fake, real, abbr or ''), [(a, a + 81), (a + 110, a + 111)], (a, a + 49))

# ---------- stadiums ----------
stad_rows = [l.split('|') for l in open('names/stadiums.txt').read().splitlines() if l and not l.startswith('#')]
stads = {}
for i in range(35):
    a = STADIUMS + 61 * i
    stads[d[a:a + 61].split(b'\0')[0].decode()] = a
for fake, real in stad_rows:
    if fake not in stads:
        warn.append('stadium not found: ' + fake)
        continue
    a = stads[fake]
    put(a, field(real, 61))
    add_group('stadium %s -> %s' % (fake, real), [(a, a + 61)])

# ---------- league slots in the database (two 21-byte names each) ----------
for fake, real in [('League -England-', 'English Premiership'), ('League -France-', 'Ligue 1'),
                   ('League -Germany-', 'Bundesliga')]:
    hits = [m.start() for m in re.finditer(re.escape(fake.encode() + b'\0'), d) if 0x181f000 < m.start() < 0x1821000]
    assert len(hits) == 2 and hits[1] - hits[0] == 21, (fake, hits)
    a = hits[0]
    put(a, field(real, 21))
    put(a + 21, field(real, 21))
    add_group('league %s -> %s' % (fake, real), [(a, a + 42)])

# ---------- competition texts: pointers moved to new strings ----------
SUBS = [('WEFA Championships', 'UEFA Champions League'), ('WEFA Masters Cup', 'UEFA Cup'),
        ('International Cup', 'World Cup'), ('European Cup', 'European Championship'),
        ('African Cup', 'African Cup of Nations'), ('Africa Cup', 'African Cup of Nations'),
        ('American Cup', 'Copa America'), ('America Cup', 'Copa America'),
        ('Asia-Oceanian Cup', 'Asian Nations Cup'), ('Asia Cup', 'Asian Nations Cup'),
        ('England League', 'English Premiership'), ('French League', 'Ligue 1'), ('German League', 'Bundesliga'),
        ('Italian Cup', 'Coppa Italia'), ('Spanish Cup', 'Copa del Rey'), ('Netherlands Cup', 'KNVB Cup'),
        ('England Cup', 'FA Cup'), ('French Cup', 'Coupe de France'), ('German Cup', 'DFB-Pokal')]
ents = json.load(open('names/text_entries.json'))
strbuf = bytearray()
text_groups = []
for ea, idx, la, lb, p, t in ents:
    s = t
    for f, r in SUBS:
        s = re.sub(r'\b' + re.escape(f) + r'\b', r, s)
    if s == t:
        continue
    q = STRINGS + len(strbuf)
    b = s.encode('utf-8') + b'\0'
    strbuf += b + b'\0' * ((-len(b)) % 4)
    assert d[ea + 8:ea + 12] == struct.pack('<I', p)
    w1 = len(b) | (len(s) << 16)
    w2 = q
    text_groups.append((t, s, ea, p & 0xffff, [(ea + 4, w1), (ea + 8, w2)]))


def group_words(ranges):
    """Aligned words holding a changed byte inside ranges; bytes outside ranges keep the old value."""
    inside = lambda x: any(s <= x < e for s, e in ranges)
    out = []
    for s, e in ranges:
        for w in range(s & ~3, e, 4):
            if any(inside(x) and d[x] != new[x] for x in range(w, w + 4)) and w not in [a for a, _ in out]:
                b = bytes(new[x] if inside(x) else d[x] for x in range(w, w + 4))
                out.append((w, struct.unpack('<I', b)[0]))
    return out

# ---------- emit ----------
used = {}
lines = []
for label, g1, g2, ranges in groups:
    words = group_words(ranges)
    for w, _ in words:
        assert w not in used, ('shared word', hex(w), label, used.get(w))
        used[w] = label
    v1, v2 = struct.unpack_from('<H', d, g1)[0], struct.unpack_from('<H', d, g2)[0]
    assert len(words) < 255
    lines.append(('// ' + label).rstrip())
    lines.append('patch=1,EE,E0%02X%04X,extended,%08X' % (len(words) + 1, v1, g1))
    lines.append('patch=1,EE,E0%02X%04X,extended,%08X' % (len(words), v2, g2))
    lines += ['patch=1,EE,2%07X,extended,%08X' % (w, v) for w, v in words]

text_lines = ['// competition names: new texts']
text_lines += ['patch=1,EE,%08X,word,%08X' % (STRINGS + i, struct.unpack_from('<I', strbuf, i)[0])
               for i in range(0, len(strbuf), 4)]
for t, s, ea, g, ws in text_groups:
    text_lines.append(('// %s -> %s' % (t, s)).rstrip())
    text_lines.append('patch=1,EE,E0%02X%04X,extended,%08X' % (len(ws) + 1, g, ea + 8))
    text_lines.append('patch=1,EE,E0%02X%04X,extended,%08X' % (len(ws), struct.unpack_from('<H', d, ea + 10)[0], ea + 10))
    text_lines += ['patch=1,EE,2%07X,extended,%08X' % (w, v) for w, v in ws]

json.dump({'groups': [(g1, struct.unpack_from('<H', d, g1)[0], group_words(ranges))
                      for label, g1, g2, ranges in groups],
           'strings': [(STRINGS + i, struct.unpack_from('<I', strbuf, i)[0]) for i in range(0, len(strbuf), 4)],
           'text': [(ea + 8, g, ws) for t, s, ea, g, ws in text_groups]},
          open('names/live_names.json', 'w'))
open('names/section.txt', 'w').write('\n'.join(text_lines + lines) + '\n')
print('groups', len(groups), 'text', len(text_groups), 'string bytes', len(strbuf), 'lines', len(lines) + len(text_lines))
for r in report:
    print(r)
for t, s, *_ in text_groups:
    print('TEXT %r -> %r' % (t, s))
print('WARN', warn)
