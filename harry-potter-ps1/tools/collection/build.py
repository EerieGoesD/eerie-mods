# Build the "Collection" pause-menu screen for Harry Potter and the Philosopher's Stone (PS1, NTSC-U SLUS-01417):
# a fourth pause item under Quit Game that opens a table of every room with beans or wizard cards still to pick up,
# under the name of its area, and "Current Location:" with the room Harry stands in.
# Writes Collection/SLUS-01417.cht (DuckStation patch file, Gameshark 90 lines) and
# Collection/gamesettings_SLUS-01417.ini (the lines that turn it on).
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from psxasm import assemble
from areas import locations
from roomtable import room_table

OUT = os.path.join(HERE, '..', '..', 'Collection')
BASE = 0x8007D800          # code and data: 0x8007D400-0x8007F134 is zero in every map and no game code points there
VARS = 0x8007D780          # variables (not written by the patch)
PAGE, CNT, CARDS, NUMBUF, NUMTMP = VARS, VARS + 0x10, VARS + 0x20, VARS + 0x30, VARS + 0x40
SUMS, TOTS = VARS + 0x50, VARS + 0x60   # beans, cards still there: one area, all areas
RULEP = VARS + 0x70       # the shift rules of the area being counted
DATA = 0x801F8000         # areas, rooms, names, seeds: 0x801F8000-0x801FFB50 is zero in every dump (the stack never
LINES = 0x801FB800        # comes below 0x801FFB50); LINES = this frame's table lines (area | 1 = its name, room, 0)
LINES_END = 0x801FC000
GOT = 0x800827EC          # beans collected, yellow blue green red (save +0x1668, words, x4096), as the pause screen
NEED = 0x8007CACC         # shows them (0x8002F030), and each colour's total (words, x4096)

# glyph widths of the game font (table at *0x800789C8, 8 bytes per character code, first byte = width), codes 0x20-0x7E
WIDTH = [4, 5, 7, 20, 16, 17, 16, 4, 6, 6, 9, 9, 5, 6, 5, 7, 9, 9, 9, 9, 9, 9, 9, 9, 9, 9, 5, 5, 20, 9, 20, 7, 32, 12, 11,
         12, 13, 11, 10, 13, 14, 7, 9, 12, 12, 17, 13, 14, 11, 14, 12, 10, 11, 13, 12, 17, 12, 12, 12, 20, 8, 20, 20, 20,
         9, 9, 8, 9, 8, 6, 9, 9, 5, 5, 9, 5, 13, 9, 9, 9, 9, 7, 7, 6, 9, 8, 11, 9, 9, 8, 7, 20, 8, 20, 5]

def game(c):
    """ASCII character -> the game's character code (lowercase letters are stored one lower)."""
    o = ord(c)
    return o - 1 if 0x61 <= o <= 0x7a else o

def width(s):
    return sum(WIDTH[game(c) - 0x20] for c in s)

def words_of(b):
    b = b + b'\0' * (-len(b) % 4)
    return ['.word 0x%08x' % struct.unpack_from('<I', b, i)[0] for i in range(0, len(b), 4)]

def ascii_z(s):
    return words_of(s.encode() + b'\0')

def game_z(s):
    return words_of(b''.join(struct.pack('<H', game(c)) for c in s) + b'\0\0')

# ---- layout (screen is 512 wide; the game's menu lines are 0x12 apart, its text 0x10 high) ----
ROWS = 7                  # area rows per page; the Total Left row goes under them
Y_TITLE = 0x36            # where the game draws "Paused"
Y_HEAD = 0x4A
Y_LOC = 0x1C            # Current Location, where the pause screen shows the card count
LOC_LABEL = 'Current Location: '
NAME_BUF = 0x80079148     # loaded level file name, "T1L<level>M<map 3 digits>"
Y_ROW0 = 0x5C
Y_ROW_STEP = 0x10
Y_TOTAL = Y_ROW0 + ROWS * Y_ROW_STEP + 2
Y_FOOT = 0xE0
TOTAL_LABEL = 'Total Left'
Y_ITEM = 0xE0             # the new pause item, under Quit Game (0xCE)
COLOUR = [0x1090B0, 0xFF6838, 0x30B838, 0x3838FF, 0x808080, 0x585858]   # yellow blue green red beans, white, grey
WHITE, GREY = 4, 5        # draw_str takes an index into COLOUR (0xBBGGRR words, 0x80 = normal brightness)

INDENT = 10               # room names sit under their area's name, this far in

def layout(areas):
    """Column x positions, the whole table centred on the 512-wide screen."""
    name_w = max([width(a) for a, rooms in areas] + [INDENT + width(r) for a, rooms in areas for r, _, _ in rooms]
                 + [width(TOTAL_LABEL)])
    num_w = width('000')
    beans_w = max(width('Beans'), num_w) + 24
    cards_w = max(width('Cards'), num_w)
    total = name_w + 24 + beans_w + cards_w
    x_name = (512 - total) // 2
    x_beans = x_name + name_w + 24
    x_cards = x_beans + beans_w
    assert x_name >= 16 and x_cards + cards_w <= 512 - 16, (x_name, x_cards)
    return x_name, x_beans, x_cards

def data_source(areas, maps):
    """The tables at DATA: AREA_LIST (area records: name, its rooms, 0), room records (name, item count, rules,
    items), SEEDMAPS (level << 4 | map, seeds, seed count, room names: name and x of Current Location), LOCS."""
    d = ['CODE_END:', 'AREA_LIST:'] + ['.word AREA_%d' % k for k in range(len(areas))] + ['.word 0']
    rules_of = {}
    for k, (aname, rooms) in enumerate(areas):
        d += ['AREA_%d:' % k, '.word ANAME_%d' % k] + ['.word ROOM_%d_%d' % (k, j) for j in range(len(rooms))] + ['.word 0']
        for j, (rname, items, rules) in enumerate(rooms):
            key = tuple(map(tuple, rules))
            if rules and key not in rules_of:
                rules_of[key] = 'RULES_%d' % len(rules_of)
            d += ['ROOM_%d_%d:' % (k, j), '.word RNAME_%d_%d' % (k, j), '.word %d' % len(items),
                  '.word ' + rules_of[key] if rules else '.word 0']
            d += ['.word 0x%08x' % (i | n << 16 | kind << 24) for i, n, kind in items]
    for key, lab in rules_of.items():
        assert all(0 < t < 0x10000 and -0x80 <= inc < 0x80 and inc and 0 <= f < 0x10000 and v in (0, 1) and mv in (0, 1)
                   for t, inc, f, v, mv in key)
        d += [lab + ':']
        for t, inc, f, v, mv in key:
            d += ['.word 0x%08x' % (t | (inc & 0xff) << 16 | v << 24 | mv << 25), '.word %d' % f]
        d += ['.word 0']
    for k, (aname, rooms) in enumerate(areas):
        d += ['ANAME_%d:' % k] + ascii_z(aname)
        for j, (rname, items, rules) in enumerate(rooms):
            d += ['RNAME_%d_%d:' % (k, j)] + ascii_z(rname)
    # Current Location: the room of the nearest seed (see roomseeds.py)
    d += ['SEEDMAPS:']
    for (lv, mp), names, seeds in maps:
        d += ['.word %d' % (lv << 4 | mp), '.word SEEDS_%d%d' % (lv, mp), '.word %d' % len(seeds), '.word MNAMES_%d%d' % (lv, mp)]
    d += ['.word -1']
    lnames = {}
    def lname(n):
        if n not in lnames:
            lnames[n] = 'LNAME_%d' % len(lnames)
        return lnames[n]
    for (lv, mp), names, seeds in maps:
        assert all(0 <= x < 0x10000 and 0 <= z < 0x10000 and -0x8000 <= y < 0x8000 and 0 <= r < len(names) for x, z, y, r in seeds)
        d += ['SEEDS_%d%d:' % (lv, mp)] + words_of(b''.join(struct.pack('<HHhBx', x, z, y, r) for x, z, y, r in seeds))
        d += ['MNAMES_%d%d:' % (lv, mp)]
        for n in names:
            d += ['.word ' + lname(n), '.word %d' % ((512 - width(LOC_LABEL) - width(n)) // 2)]
    # levels without seeds: one name for the whole level file
    d += ['LOCS:']
    for (lv, mp), name in sorted(locations().items()):
        d += ['.word %d' % (lv << 4 | mp), '.word ' + lname(name), '.word %d' % ((512 - width(LOC_LABEL) - width(name)) // 2)]
    d += ['.word -1']
    for n, lab in lnames.items():
        d += [lab + ':'] + ascii_z(n)
    return '\n'.join(d)

def source(areas, D):
    X_NAME, x_beans, x_cards = layout(areas)
    X_ROOM = X_NAME + INDENT
    foot = '{ } Page 0/0        [ Back'
    x_foot = (512 - width(foot)) // 2
    done = 'Everything collected!'
    x_done = (512 - width(done)) // 2
    data = []
    for lab, s in (('S_AREA', 'Area'), ('S_BEANS', 'Beans'), ('S_CARDS', 'Cards'),
                   ('S_PAGE', '{ } Page '), ('S_SLASH', '/'), ('S_BACK', '        [ Back'), ('S_DONE', done), ('S_TOTAL', TOTAL_LABEL)):
        data += [lab + ':'] + ascii_z(s)
    data += ['S_LOC:'] + ascii_z(LOC_LABEL)
    data += ['T_COLL:'] + game_z('Collection')
    data += ['COLOURS:'] + ['.word 0x%06x' % c for c in COLOUR]
    data += ['COLS:', '.word %d' % x_beans, '.word %d' % x_cards, '.word 0']

    return r'''
; ===== pause menu: draw Quit Game as before, then Collection under it (replaces jal 0x80019ECC at 0x8002B948) =====
coll_item:
  addiu sp, sp, -0x20
  sw ra, 0x18(sp)
  jal 0x80019ecc
  sw a3, 0x14(sp)
  la a0, T_COLL
  li a1, %(Y_ITEM)d
  li a2, 8
  lw a3, 0x14(sp)
  jal 0x80019ecc
  nop
  lw ra, 0x18(sp)
  nop
  jr ra
  addiu sp, sp, 0x20

; ===== confirm on Collection: open it (replaces j 0x8002BB4C at 0x8002BAF4; v1 = cursor) =====
coll_confirm:
  li v0, 8
  bne v1, v0, cc_out
  li v0, 9
  lui at, 0x8008
  sb v0, -0x3960(at)
  lui at, hi(%(PAGE)d)
  sb zero, lo(%(PAGE)d)(at)
cc_out:
  j 0x8002bb4c
  nop

; ===== title: "Collection" in place of "Paused" while it is open (replaces jal 0x8001A044 at 0x8002B8D8) =====
coll_title:
  lui t0, 0x8008
  lb t0, -0x3960(t0)
  li t1, 9
  bne t0, t1, ct_out
  nop
  la a0, T_COLL
ct_out:
  j 0x8001a044
  nop

; ===== the pause HUD (beans, cards, spells) is not drawn while it is open (replaces jal 0x8002E520 at 0x80030420) =====
coll_hud:
  lui t0, 0x8008
  lb t0, -0x3960(t0)
  li t1, 9
  bne t0, t1, ch_draw
  lui t2, 0x8007
  lw t2, 0x75f4(t2)
  li t1, 1
  beq t2, t1, ch_skip
  nop
ch_draw:
  j 0x8002e520
  nop
ch_skip:
  jr ra
  nop

; ===== past the menu items (replaces 0x8002BB5C-60: j coll_screen / addiu v0, zero, 0x11; a3 = cursor) =====
coll_screen:
  beq a3, v0, cs_quit
  li v0, 9
  bne a3, v0, cs_out
  nop
  jal coll_main
  nop
cs_out:
  j 0x8002d254
  nop
cs_quit:
  j 0x8002bb68
  nop

; ----- v0 = bytes left in this frame's primitive buffer -----
prim_room:
  lui t0, 0x8007
  lw t0, 0x7870(t0)
  lui t1, 0x8008
  addiu t1, t1, -0x719c
  sll t0, t0, 2
  addu t2, t1, t0
  lw t3, 0(t2)
  lw t4, 0x10(t1)
  lw t5, 0x14(t1)
  addu t6, t1, t0
  lw t6, 0x10(t6)
  subu t5, t5, t4
  addu t6, t6, t5
  jr ra
  subu v0, t6, t3

; ----- draw_str(a0 ascii, a1 x, a2 y, a3 colour index) -> v0 = x after; draws nothing when the buffer is nearly full -----
draw_str:
  addiu sp, sp, -0x28
  sw ra, 0x20(sp)
  sw s0, 0x10(sp)
  sw s1, 0x14(sp)
  sw s2, 0x18(sp)
  sw s3, 0x1c(sp)
  move s0, a0
  move s1, a1
  move s2, a2
  sll t0, a3, 2
  la t1, COLOURS
  addu t1, t1, t0
  lw s3, 0(t1)
  jal prim_room
  nop
  slti v0, v0, 0x1000
  bnez v0, ds_end
  nop
ds_loop:
  lbu a0, 0(s0)
  nop
  beqz a0, ds_end
  addiu s0, s0, 1
  sltiu t0, a0, 0x61
  bnez t0, ds_draw
  sltiu t0, a0, 0x7b
  beqz t0, ds_draw
  nop
  addiu a0, a0, -1
ds_draw:
  move a1, s1
  move a2, s2
  jal 0x80019780
  move a3, s3
  j ds_loop
  addu s1, s1, v0
ds_end:
  move v0, s1
  lw ra, 0x20(sp)
  lw s0, 0x10(sp)
  lw s1, 0x14(sp)
  lw s2, 0x18(sp)
  lw s3, 0x1c(sp)
  jr ra
  addiu sp, sp, 0x28

; ----- num_str(a0 value) -> v0 = NUMBUF holding its digits -----
num_str:
  li t0, 10
  la t4, %(NUMTMP)d
  move t5, t4
ns_loop:
  divu a0, t0
  mflo a0
  mfhi t1
  addiu t1, t1, 0x30
  sb t1, 0(t5)
  bnez a0, ns_loop
  addiu t5, t5, 1
  la a1, %(NUMBUF)d
  move v0, a1
ns_copy:
  addiu t5, t5, -1
  lbu t1, 0(t5)
  nop
  sb t1, 0(a1)
  bne t5, t4, ns_copy
  addiu a1, a1, 1
  jr ra
  sb zero, 0(a1)

; ----- area_scan(a0 area) -> CNT[0..4] halfwords (yellow blue green red frogs still there), CARDS (bytes, 0 ends),
;       v0 = nonzero when anything is still there -----
area_scan:
  addiu sp, sp, -0x18
  sw ra, 0x10(sp)
  la t9, %(CNT)d
  sw zero, 0(t9)
  sw zero, 4(t9)
  sw zero, 8(t9)
  la t8, %(CARDS)d
  sw zero, 0(t8)
  sw zero, 4(t8)
  lw t0, 4(a0)
  lw t1, 8(a0)
  la t2, %(RULEP)d
  sw t1, 0(t2)
  addiu t1, a0, 12
  lui t7, 0x8008
  addiu t7, t7, 0x1184
as_item:
  beqz t0, as_sum
  addiu t0, t0, -1
  lhu t2, 0(t1)
  lbu t3, 2(t1)
  lbu t4, 3(t1)
  addiu t1, t1, 4
  sltiu t5, t4, 5
  bnez t5, as_flags
  li t5, 5
  beq t4, t5, as_cards
  sltiu t5, t4, 12
  bnez t5, as_packets
  nop
; horklump nest: byte var t2 counts the beans taken out of t3
  addiu t4, t4, -12
  addu t5, t7, t2
  lb t5, 0x12d9(t5)
  nop
  bgez t5, as_n1
  nop
  move t5, zero
as_n1:
  subu t5, t3, t5
  blez t5, as_item
  sll t4, t4, 1
  addu t4, t9, t4
  lhu t6, 0(t4)
  nop
  addu t6, t6, t5
  j as_item
  sh t6, 0(t4)
; bean packets: each byte var counts the hits, 5 beans each
as_packets:
  addiu t4, t4, -8
  sll t4, t4, 1
  addu t4, t9, t4
as_p1:
  beqz t3, as_item
  addiu t3, t3, -1
  addu t5, t7, t2
  lb t5, 0x12d9(t5)
  addiu t2, t2, 1
  bgez t5, as_p2
  nop
  move t5, zero
as_p2:
  li t6, 5
  subu t5, t6, t5
  blez t5, as_p1
  nop
  lhu t6, 0(t4)
  nop
  addu t6, t6, t5
  j as_p1
  sh t6, 0(t4)
; wizard cards: card N is flag 170+N
as_cards:
  beqz t3, as_item
  addiu t3, t3, -1
  addiu t5, t2, 170
  srl t6, t5, 3
  addu t6, t7, t6
  lbu t6, 0x14f5(t6)
  andi t5, t5, 7
  srlv t6, t6, t5
  andi t6, t6, 1
  bnez t6, as_c1
  nop
  sb t2, 0(t8)
  addiu t8, t8, 1
as_c1:
  j as_cards
  addiu t2, t2, 1
; beans of colour t4 (0-3) or frogs (4): one flag each
as_flags:
  sll t4, t4, 1
  addu t4, t9, t4
as_f1:
  beqz t3, as_item
  addiu t3, t3, -1
  jal flag_now
  move a0, t2
  bnez v0, as_f1
  addiu t2, t2, 1
  lhu t6, 0(t4)
  nop
  addiu t6, t6, 1
  j as_f1
  sh t6, 0(t4)
as_sum:
  lw v0, 0(t9)
  lw t0, 4(t9)
  lw t1, 8(t9)
  or v0, v0, t0
  lw t0, 0x10(t9)
  or v0, v0, t1
  or v0, v0, t0
  lw ra, 0x10(sp)
  nop
  jr ra
  addiu sp, sp, 0x18

;----- flag_now(a0 flag number as logged in the test copy) -> v0 = that thing's flag in the save (0/1). Walks the
;       area's rules (two words each, sorted: T | inc << 16 | value << 24 | moves << 25, then a flag): while
;       a0 >= T, inc (signed) is added when the flag has that value; with moves set the flag is itself moved by what
;       the rules before it added. Uses a0-a3, v0, v1, t5, t6 only (area_scan keeps the rest).
flag_now:
  la a1, %(RULEP)d
  lw a1, 0(a1)
  lui a3, 0x8008
  addiu a3, a3, 0x1184
  beqz a1, fn_read
  move v1, a0
fn_rule:
  lw a2, 0(a1)
  nop
  beqz a2, fn_read
  andi v0, a2, 0xffff
  sltu v0, a0, v0
  bnez v0, fn_read
  lw t5, 4(a1)
  addiu a1, a1, 8
  srl t6, a2, 25
  andi t6, t6, 1
  beqz t6, fn_cond
  nop
  addu t5, t5, v1
  subu t5, t5, a0
fn_cond:
  srl v0, t5, 3
  addu v0, a3, v0
  lbu v0, 0x14f5(v0)
  andi t5, t5, 7
  srlv v0, v0, t5
  andi v0, v0, 1
  srl t6, a2, 24
  andi t6, t6, 1
  bne v0, t6, fn_rule
  sll t6, a2, 8
  sra t6, t6, 24
  j fn_rule
  addu v1, v1, t6
fn_read:
  srl v0, v1, 3
  addu v0, a3, v0
  lbu v0, 0x14f5(v0)
  andi t5, v1, 7
  srlv v0, v0, t5
  jr ra
  andi v0, v0, 1

; ----- next area after a0 -> v0 -----
area_next:
  lw v0, 4(a0)
  nop
  sll v0, v0, 2
  addu v0, v0, a0
  jr ra
  addiu v0, v0, 12

; ----- area_sums(a0 area) -> SUMS words: beans, cards still there, 0, colour of the beans (an area has one
;       colour); v0 = nonzero when anything is -----
area_sums:
  addiu sp, sp, -0x18
  sw ra, 0x10(sp)
  jal area_scan
  nop
; a colour whose count on the pause screen is full (collected >= its total) is not counted: more of it adds nothing
  la t9, %(CNT)d
  la t5, %(GOT)d
  la t6, %(NEED)d
  li t4, 4
asf_loop:
  lw t0, 0(t5)
  lw t1, 0(t6)
  addiu t5, t5, 4
  blez t1, asf_next
  addiu t6, t6, 4
  slt t2, t0, t1
  bnez t2, asf_next
  nop
  sh zero, 0(t9)
asf_next:
  addiu t4, t4, -1
  bnez t4, asf_loop
  addiu t9, t9, 2
  la t9, %(CNT)d
  lhu t0, 0(t9)
  lhu t1, 2(t9)
  lhu t2, 4(t9)
  lhu t3, 6(t9)
  lhu t4, 8(t9)
  li t7, %(WHITE)d
  beqz t3, asc_2
  nop
  li t7, 3
asc_2:
  beqz t2, asc_1
  nop
  li t7, 2
asc_1:
  beqz t1, asc_0
  nop
  li t7, 1
asc_0:
  beqz t0, asc_d
  nop
  move t7, zero
asc_d:
  addu t0, t0, t1
  addu t0, t0, t2
  addu t0, t0, t3
  la t8, %(CARDS)d
  move t5, zero
asu_card:
  lbu t6, 0(t8)
  addiu t8, t8, 1
  beqz t6, asu_done
  nop
  j asu_card
  addiu t5, t5, 1
asu_done:
  la t9, %(SUMS)d
  sw t0, 0(t9)
  sw t5, 4(t9)
  sw zero, 8(t9)
  sw t7, 12(t9)
  or v0, t0, t5
  lw ra, 0x10(sp)
  nop
  jr ra
  addiu sp, sp, 0x18

; ----- draw_nums(a0 counts, a1 y, a2 nonzero = draw 0 too, a3 colour of the beans number) in the Beans and
;       Cards columns -----
draw_nums:
  addiu sp, sp, -0x30
  sw ra, 0x28(sp)
  sw s0, 0x10(sp)
  sw s1, 0x14(sp)
  sw s2, 0x18(sp)
  sw s3, 0x1c(sp)
  sw s4, 0x20(sp)
  move s0, a0
  move s1, a1
  move s3, a2
  move s4, a3
  la s2, COLS
dn_loop:
  lw a0, 0(s0)
  nop
  bnez a0, dn_draw
  nop
  beqz s3, dn_next
  nop
dn_draw:
  jal num_str
  nop
  move a0, v0
  lw a1, 0(s2)
  move a2, s1
  jal draw_str
  move a3, s4
dn_next:
  li s4, %(WHITE)d
  addiu s0, s0, 4
  addiu s2, s2, 4
  lw t0, 0(s2)
  nop
  bnez t0, dn_loop
  nop
  lw ra, 0x28(sp)
  lw s0, 0x10(sp)
  lw s1, 0x14(sp)
  lw s2, 0x18(sp)
  lw s3, 0x1c(sp)
  lw s4, 0x20(sp)
  jr ra
  addiu sp, sp, 0x30

; ----- draw_area(a0 area, a1 y): name, then how many beans and cards are still there -----
draw_area:
  addiu sp, sp, -0x20
  sw ra, 0x18(sp)
  sw s0, 0x10(sp)
  sw s1, 0x14(sp)
  move s0, a0
  jal area_sums
  move s1, a1
  lw a0, 0(s0)
  li a1, %(X_ROOM)d
  move a2, s1
  jal draw_str
  li a3, %(WHITE)d
  la a0, %(SUMS)d
  lw a3, 12(a0)
  move a1, s1
  jal draw_nums
  move a2, zero
  lw ra, 0x18(sp)
  lw s0, 0x10(sp)
  lw s1, 0x14(sp)
  jr ra
  addiu sp, sp, 0x20

; ----- "Current Location: <room>", centred at Y_LOC: the room of the seed nearest Harry (cost dx*dx + dz*dz +
;       (8*dy)^2 in 256-unit steps, dy = height difference beyond 4 steps); levels without seeds: the level's name -----
draw_loc:
  addiu sp, sp, -0x20
  sw ra, 0x18(sp)
  sw s0, 0x10(sp)
  lui t0, 0x8008
  lbu t1, %(LVL_OFF)d(t0)
  lbu t2, %(MAP_OFF)d(t0)
  addiu t1, t1, -0x30
  addiu t2, t2, -0x30
  sll t1, t1, 4
  or t1, t1, t2
  la s0, %(SEEDMAPS)d
dl_seek:
  lw t3, 0(s0)
  nop
  bltz t3, dl_locs
  nop
  beq t3, t1, dl_seeds
  nop
  j dl_seek
  addiu s0, s0, 16
; Harry: *0x80078A14 without its 0x80 (0 or past 2 MB: no Harry, the level's name instead)
dl_seeds:
  lui t0, 0x8008
  lw t0, -0x75ec(t0)
  lui t2, 0x20
  sltu t2, t0, t2
  beqz t2, dl_locs
  nop
  beqz t0, dl_locs
  lui t2, 0x8000
  or t0, t0, t2
  lw t2, 0x34(t0)
  lw t3, 0x38(t0)
  lw t4, 0x3c(t0)
  sra t2, t2, 8
  sra t3, t3, 8
  sra t4, t4, 8
  lw t5, 4(s0)
  lw t6, 8(s0)
  lui t7, 0x7fff
  move t8, zero
dl_s:
  beqz t6, dl_name
  addiu t6, t6, -1
  lhu a0, 0(t5)
  lhu a1, 2(t5)
  lh a2, 4(t5)
  subu a0, t2, a0
  subu a1, t4, a1
  subu a2, t3, a2
  bgez a2, dl_y
  nop
  subu a2, zero, a2
dl_y:
  addiu a2, a2, -4
  bgez a2, dl_y2
  nop
  move a2, zero
dl_y2:
  sll a2, a2, 3
  mult a0, a0
  mflo a0
  nop
  nop
  mult a1, a1
  mflo a1
  nop
  nop
  mult a2, a2
  mflo a2
  addu a0, a0, a1
  addu a0, a0, a2
  sltu v0, a0, t7
  beqz v0, dl_s_next
  nop
  move t7, a0
  lbu t8, 6(t5)
dl_s_next:
  j dl_s
  addiu t5, t5, 8
dl_name:
  lw t0, 12(s0)
  sll t8, t8, 3
  j dl_draw
  addu s0, t0, t8
dl_locs:
  la s0, %(LOCS)d
dl_loop:
  lw t3, 0(s0)
  nop
  bltz t3, dl_out
  nop
  beq t3, t1, dl_found
  nop
  j dl_loop
  addiu s0, s0, 12
dl_found:
  addiu s0, s0, 4
; s0 = [name, x of the label]
dl_draw:
  la a0, S_LOC
  lw a1, 4(s0)
  li a2, %(Y_LOC)d
  jal draw_str
  li a3, %(GREY)d
  lw a0, 0(s0)
  move a1, v0
  li a2, %(Y_LOC)d
  jal draw_str
  li a3, %(WHITE)d
dl_out:
  lw ra, 0x18(sp)
  lw s0, 0x10(sp)
  jr ra
  addiu sp, sp, 0x20

; ----- the Collection screen, each frame while the cursor is 9 -----
coll_main:
  addiu sp, sp, -0x40
  sw ra, 0x38(sp)
  sw s0, 0x10(sp)
  sw s1, 0x14(sp)
  sw s2, 0x18(sp)
  sw s3, 0x1c(sp)
  sw s4, 0x20(sp)
  sw s5, 0x24(sp)
  sw s6, 0x28(sp)
  sw s7, 0x2c(sp)
; TOTS = beans, cards still there in all rooms; LINES = the table: each area with something left (its name,
; entry | 1) and under it its rooms with something left; an area going on over a page gets its name again on
; top, and an area name never stands alone at the foot of a page (0 = empty line)
  la t0, %(TOTS)d
  sw zero, 0(t0)
  sw zero, 4(t0)
  sw zero, 8(t0)
  la s0, %(AREA_LIST)d
  la s4, %(LINES)d
  move s6, zero
cm_area:
  lw s5, 0(s0)
  nop
  beqz s5, cm_counted
  move s7, zero
  addiu s2, s5, 4
cm_room:
  lw a0, 0(s2)
  nop
  beqz a0, cm_area_next
  nop
  jal area_sums
  nop
  beqz v0, cm_room_next
  nop
  la t0, %(SUMS)d
  la t1, %(TOTS)d
  lw t4, 4(t0)
  lw t3, 4(t1)
  nop
  addu t3, t3, t4
  sw t3, 4(t1)
  li t0, %(ROWS)d
  bne s6, t0, cm_l1
  nop
  move s6, zero
cm_l1:
  bnez s7, cm_l3
  li t0, %(ROWS_M1)d
  bne s6, t0, cm_l2
  nop
  sw zero, 0(s4)
  addiu s4, s4, 4
  move s6, zero
cm_l2:
  ori t1, s5, 1
  sw t1, 0(s4)
  addiu s4, s4, 4
  addiu s6, s6, 1
  j cm_l4
  li s7, 1
cm_l3:
  bnez s6, cm_l4
  ori t1, s5, 1
  sw t1, 0(s4)
  addiu s4, s4, 4
  addiu s6, s6, 1
cm_l4:
  lw t1, 0(s2)
  nop
  sw t1, 0(s4)
  addiu s4, s4, 4
  addiu s6, s6, 1
cm_room_next:
  j cm_room
  addiu s2, s2, 4
cm_area_next:
  j cm_area
  addiu s0, s0, 4
cm_counted:
; Total Left beans = what the pause screen still needs: total - collected of each colour
  la t5, %(GOT)d
  la t6, %(NEED)d
  li t4, 4
  move t3, zero
ct_loop:
  lw t0, 0(t5)
  lw t1, 0(t6)
  addiu t5, t5, 4
  addiu t6, t6, 4
  subu t2, t1, t0
  blez t2, ct_next
  nop
  addu t3, t3, t2
ct_next:
  addiu t4, t4, -1
  bnez t4, ct_loop
  nop
  sra t3, t3, 12
  la t0, %(TOTS)d
  sw t3, 0(t0)
; s1 = lines, s2 = pages
  la t0, %(LINES)d
  subu s1, s4, t0
  srl s1, s1, 2
  addiu s2, s1, %(ROWS_M1)d
  li t0, %(ROWS)d
  divu s2, t0
  mflo s2
  bnez s2, cm_input
  nop
  li s2, 1
cm_input:
  lui t0, 0x8008
  lw t1, -0x7214(t0)
  nop
  andi t2, t1, 0x7000
  beqz t2, cm_page
  li t3, 8
  lui at, 0x8008
  sb t3, -0x3960(at)
  j cm_out
  sw zero, -0x7214(t0)
cm_page:
  la t4, %(PAGE)d
  lbu s3, 0(t4)
  andi t2, t1, 0x60
  beqz t2, cm_prev
  andi t2, t1, 0x90
  addiu s3, s3, 1
cm_prev:
  beqz t2, cm_wrap
  nop
  addiu s3, s3, -1
cm_wrap:
  bgez s3, cm_w1
  nop
  addiu s3, s2, -1
cm_w1:
  slt t2, s3, s2
  bnez t2, cm_w2
  nop
  move s3, zero
cm_w2:
  sb s3, 0(t4)
  sw zero, -0x7214(t0)
  jal draw_loc
  nop
; header
  la a0, S_AREA
  li a1, %(X_NAME)d
  li a2, %(Y_HEAD)d
  jal draw_str
  li a3, %(GREY)d
  la a0, S_BEANS
  li a1, %(x_beans)d
  li a2, %(Y_HEAD)d
  jal draw_str
  li a3, %(GREY)d
  la a0, S_CARDS
  li a1, %(x_cards)d
  li a2, %(Y_HEAD)d
  jal draw_str
  li a3, %(GREY)d
  bnez s1, cm_rows
  nop
  la a0, S_DONE
  li a1, %(x_done)d
  li a2, %(Y_ROW0)d
  jal draw_str
  li a3, %(WHITE)d
  j cm_foot
  nop
; lines of this page: s3 = line, s0 = its entry, s4 = row on the page
cm_rows:
  sll t0, s3, 3
  subu s3, t0, s3
  sll t0, s3, 2
  la s0, %(LINES)d
  addu s0, s0, t0
  move s4, zero
cm_row:
  slt t0, s3, s1
  beqz t0, cm_total
  sltiu t0, s4, %(ROWS)d
  beqz t0, cm_total
  nop
  lw a0, 0(s0)
  sll a1, s4, 4
  beqz a0, cm_r_next
  addiu a1, a1, %(Y_ROW0)d
  andi t0, a0, 1
  beqz t0, cm_r_room
  nop
  lw a0, -1(a0)
  move a2, a1
  li a1, %(X_NAME)d
  jal draw_str
  li a3, %(GREY)d
  j cm_r_next
  nop
cm_r_room:
  jal draw_area
  nop
cm_r_next:
  addiu s0, s0, 4
  addiu s3, s3, 1
  j cm_row
  addiu s4, s4, 1
cm_total:
  la a0, S_TOTAL
  li a1, %(X_NAME)d
  li a2, %(Y_TOTAL)d
  jal draw_str
  li a3, %(GREY)d
  la a0, %(TOTS)d
  li a1, %(Y_TOTAL)d
  li a3, %(WHITE)d
  jal draw_nums
  li a2, 1
cm_foot:
  la a0, S_PAGE
  li a1, %(x_foot)d
  li a2, %(Y_FOOT)d
  jal draw_str
  li a3, %(WHITE)d
  move s0, v0
  la t4, %(PAGE)d
  lbu a0, 0(t4)
  jal num_str
  addiu a0, a0, 1
  move a0, v0
  move a1, s0
  li a2, %(Y_FOOT)d
  jal draw_str
  li a3, %(WHITE)d
  la a0, S_SLASH
  move a1, v0
  li a2, %(Y_FOOT)d
  jal draw_str
  li a3, %(WHITE)d
  move s0, v0
  jal num_str
  move a0, s2
  move a0, v0
  move a1, s0
  li a2, %(Y_FOOT)d
  jal draw_str
  li a3, %(WHITE)d
  la a0, S_BACK
  move a1, v0
  li a2, %(Y_FOOT)d
  jal draw_str
  li a3, %(WHITE)d
cm_out:
  lw ra, 0x38(sp)
  lw s0, 0x10(sp)
  lw s1, 0x14(sp)
  lw s2, 0x18(sp)
  lw s3, 0x1c(sp)
  lw s4, 0x20(sp)
  lw s5, 0x24(sp)
  lw s6, 0x28(sp)
  lw s7, 0x2c(sp)
  jr ra
  addiu sp, sp, 0x40

CODE_END:
''' % dict(globals(), **locals(), **D, ROWS_M1=ROWS - 1,
                LVL_OFF=NAME_BUF + 3 - 0x80080000, MAP_OFF=NAME_BUF + 7 - 0x80080000) + '\n'.join(data)

# game code changed (address, original word, new word or label to call/jump)
def hooks(labels):
    j = lambda op, t: (op << 26) | ((t >> 2) & 0x3ffffff)
    return [
        (0x8002B980, 0x24020007, 0x24020008),               # up from Options wraps to Collection
        (0x8002BA00, 0x28420007, 0x28420008),               # down from Collection wraps to Options
        (0x8002B8EC, 0x28E20008, 0x28E20009),               # the item list is drawn for cursor 5-8
        (0x8002B948, j(3, 0x80019ECC), j(3, labels['coll_item'])),
        (0x8002BAF4, j(2, 0x8002BB4C), j(2, labels['coll_confirm'])),
        (0x8002B8D8, j(3, 0x8001A044), j(3, labels['coll_title'])),
        (0x80030420, j(3, 0x8002E520), j(3, labels['coll_hud'])),
        (0x8002BB5C, 0x24020011, j(2, labels['coll_screen'])),
        (0x8002BB60, 0x14E205BC, 0x24020011),
    ]

def lines_max(areas):
    """Most entries LINES can get: every line, plus an area name again and an empty line on each page."""
    lines = sum(1 + len(rooms) for _, rooms in areas)
    return lines + 2 * (lines // ROWS + 1)

def build():
    areas, maps = room_table()
    dwords, dlabels = assemble(DATA, data_source(areas, maps))
    assert max(dwords) + 4 <= LINES, hex(max(dwords) + 4)
    assert lines_max(areas) <= (LINES_END - LINES) // 4
    D = {k: dlabels[k] for k in ('AREA_LIST', 'SEEDMAPS', 'LOCS')}
    words, labels = assemble(BASE, source(areas, D))
    end = max(words) + 4
    assert end <= 0x8007F000, hex(end)
    words.update(dwords)
    labels.update(dlabels)
    return areas, words, labels, hooks(labels)

def check_hooks_against(exe_path, hk):
    d = open(exe_path, 'rb').read()[0x800:]
    for a, old, new in hk:
        got = struct.unpack_from('<I', d, (a & 0x1fffff) - 0x10000)[0]
        assert got == old, (hex(a), hex(got), hex(old))

if __name__ == '__main__':
    areas, words, labels, hk = build()
    exe = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'CAN.GAM')
    check_hooks_against(exe, hk)
    os.makedirs(OUT, exist_ok=True)
    lines = ['; Harry Potter and the Philosopher\'s Stone (NTSC-U, SLUS-01417): "Collection" in the pause menu.',
             '; Lists every room that still has beans or wizard cards to pick up, under its area, and the room Harry is in.',
             '; Made by eerie-mods/harry-potter-ps1/tools/collection/build.py', '',
             '[Collection]', 'Type = Gameshark', 'Activation = EndFrame']
    for a in sorted(words):
        lines.append('90%06X %08X' % (a & 0xffffff, words[a]))
    for a, old, new in hk:
        lines.append('90%06X %08X' % (a & 0xffffff, new))
    open(os.path.join(OUT, 'SLUS-01417.cht'), 'w', newline='\n').write('\n'.join(lines) + '\n')
    open(os.path.join(OUT, 'gamesettings_SLUS-01417.ini'), 'w', newline='\n').write('[Patches]\nEnable = Collection\n')
    code = [a for a in words if a < DATA]
    print('code %08X-%08X, data %08X-%08X, %d words, %d areas, %d rooms, %d hooks' % (BASE, max(code) + 4, DATA, max(words) + 4,
          len(words), len(areas), sum(len(r) for _, r in areas), len(hk)))
    for k in ('coll_item', 'coll_confirm', 'coll_title', 'coll_hud', 'coll_screen', 'coll_main', 'AREA_LIST', 'SEEDMAPS', 'LOCS'):
        print('  %-12s %08X' % (k, labels[k]))
