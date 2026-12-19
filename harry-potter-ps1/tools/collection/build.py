# Build the "Collection" pause-menu screen for Harry Potter and the Philosopher's Stone (PS1, NTSC-U SLUS-01417):
# a fourth pause item under Quit Game that opens a table of every area with beans, chocolate frogs or wizard cards
# still to pick up. Writes Collection/SLUS-01417.cht (DuckStation patch file, Gameshark 90 lines) and
# Collection/gamesettings_SLUS-01417.ini (the lines that turn it on).
import os, sys, struct
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from psxasm import assemble
from areas import table, locations

OUT = os.path.join(HERE, '..', '..', 'Collection')
BASE = 0x8007D800          # code and data: 0x8007D400-0x8007F134 is zero in every map and no game code points there
VARS = 0x8007D780          # variables (not written by the patch)
PAGE, CNT, CARDS, NUMBUF, NUMTMP = VARS, VARS + 0x10, VARS + 0x20, VARS + 0x30, VARS + 0x40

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
ROWS = 8
Y_TITLE = 0x36            # where the game draws "Paused"
Y_HEAD = 0x4A
Y_LOC = 0x1C            # Current Location, where the pause screen shows the card count
LOC_LABEL = 'Current Location: '
NAME_BUF = 0x80079148     # loaded level file name, "T1L<level>M<map 3 digits>"
Y_ROW0 = 0x5C
Y_ROW_STEP = 0x10
Y_FOOT = Y_ROW0 + ROWS * Y_ROW_STEP + 4
Y_ITEM = 0xE0             # the new pause item, under Quit Game (0xCE)
COLOUR = [0x1090B0, 0xFF6838, 0x30B838, 0x3838FF, 0x808080, 0x585858]   # yellow blue green red beans, white, grey
WHITE, GREY = 4, 5        # draw_str takes an index into COLOUR (0xBBGGRR words, 0x80 = normal brightness)
GAP = 10
CARD_GAP = 8

def layout(areas):
    """Column x positions, the whole table centred on the 512-wide screen."""
    name_w = max(width(n) for n, _ in areas)
    beans_w = width('00') * 2 + GAP * 2 + 6
    frogs_w = max(width('Frogs'), width('00')) + 16
    cards_w = max(sum(width(str(i)) + CARD_GAP for i, n, k in items if k == 5 for i in range(i, i + n)) for _, items in areas)
    total = name_w + 16 + beans_w + frogs_w + max(cards_w, width('Cards'))
    x_name = (512 - total) // 2
    x_beans = x_name + name_w + 16
    x_frogs = x_beans + beans_w
    x_cards = x_frogs + frogs_w
    assert x_name >= 16 and x_cards + max(cards_w, width('Cards')) <= 512 - 16, (x_name, x_cards, cards_w)
    return x_name, x_beans, x_frogs, x_cards

def source(areas):
    X_NAME, x_beans, x_frogs, x_cards = layout(areas)
    foot = '{ } Page 0/0        [ Back'
    x_foot = (512 - width(foot)) // 2
    done = 'Everything collected!'
    x_done = (512 - width(done)) // 2
    data = []
    for k, (name, items) in enumerate(areas):
        data += ['AREA_%d:' % k, '.word NAME_%d' % k, '.word %d' % len(items)]
        data += ['.word 0x%08x' % (i | n << 16 | kind << 24) for i, n, kind in items]
    data += ['.word 0']
    for k, (name, items) in enumerate(areas):
        data += ['NAME_%d:' % k] + ascii_z(name)
    for lab, s in (('S_AREA', 'Area'), ('S_BEANS', 'Beans'), ('S_FROGS', 'Frogs'), ('S_CARDS', 'Cards'),
                   ('S_PAGE', '{ } Page '), ('S_SLASH', '/'), ('S_BACK', '        [ Back'), ('S_DONE', done)):
        data += [lab + ':'] + ascii_z(s)
    # Current Location: (key = level << 4 | map, name, x of the label so the whole line is centred)
    names = {name: 'NAME_%d' % k for k, (name, _) in enumerate(areas)}
    extra = sorted(set(locations().values()) - set(names))
    for j, name in enumerate(extra):
        names[name] = 'LNAME_%d' % j
        data += ['LNAME_%d:' % j] + ascii_z(name)
    data += ['LOCS:']
    for (lv, mp), name in sorted(locations().items()):
        data += ['.word %d' % (lv << 4 | mp), '.word ' + names[name],
                 '.word %d' % ((512 - width(LOC_LABEL) - width(name)) // 2)]
    data += ['.word -1']
    data += ['S_LOC:'] + ascii_z(LOC_LABEL)
    data += ['T_COLL:'] + game_z('Collection')
    data += ['COLOURS:'] + ['.word 0x%06x' % c for c in COLOUR]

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
  la t9, %(CNT)d
  sw zero, 0(t9)
  sw zero, 4(t9)
  sw zero, 8(t9)
  la t8, %(CARDS)d
  sw zero, 0(t8)
  sw zero, 4(t8)
  lw t0, 4(a0)
  addiu t1, a0, 8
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
  srl t6, t2, 3
  addu t6, t7, t6
  lbu t6, 0x14f5(t6)
  andi t5, t2, 7
  srlv t6, t6, t5
  andi t6, t6, 1
  bnez t6, as_f1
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
  jr ra
  or v0, v0, t0

; ----- next area after a0 -> v0 -----
area_next:
  lw v0, 4(a0)
  nop
  sll v0, v0, 2
  addu v0, v0, a0
  jr ra
  addiu v0, v0, 8

; ----- draw_area(a0 area, a1 y) -----
draw_area:
  addiu sp, sp, -0x30
  sw ra, 0x28(sp)
  sw s0, 0x10(sp)
  sw s1, 0x14(sp)
  sw s2, 0x18(sp)
  sw s3, 0x1c(sp)
  sw s4, 0x20(sp)
  move s0, a0
  jal area_scan
  move s1, a1
  lw a0, 0(s0)
  li a1, %(X_NAME)d
  move a2, s1
  jal draw_str
  li a3, %(WHITE)d
; beans, one number per colour still there, in that colour
  li s2, %(x_beans)d
  la s3, %(CNT)d
  move s4, zero
  li s0, 4
da_bean:
  lhu a0, 0(s3)
  nop
  beqz a0, da_bean_next
  nop
  jal num_str
  nop
  move a0, v0
  move a1, s2
  move a2, s1
  jal draw_str
  move a3, s4
  addiu s2, v0, %(GAP)d
da_bean_next:
  addiu s3, s3, 2
  addiu s0, s0, -1
  bnez s0, da_bean
  addiu s4, s4, 1
; frogs
  lhu a0, 0(s3)
  nop
  beqz a0, da_cards
  nop
  jal num_str
  nop
  move a0, v0
  li a1, %(x_frogs)d
  move a2, s1
  jal draw_str
  li a3, %(WHITE)d
; cards
da_cards:
  li s2, %(x_cards)d
  la s3, %(CARDS)d
da_card:
  lbu a0, 0(s3)
  nop
  beqz a0, da_end
  addiu s3, s3, 1
  jal num_str
  nop
  move a0, v0
  move a1, s2
  move a2, s1
  jal draw_str
  li a3, %(WHITE)d
  j da_card
  addiu s2, v0, %(CARD_GAP)d
da_end:
  lw ra, 0x28(sp)
  lw s0, 0x10(sp)
  lw s1, 0x14(sp)
  lw s2, 0x18(sp)
  lw s3, 0x1c(sp)
  lw s4, 0x20(sp)
  jr ra
  addiu sp, sp, 0x30

; ----- "Current Location: <name>" for the loaded level file, centred at Y_LOC -----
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
  la s0, LOCS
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
  la a0, S_LOC
  lw a1, 8(s0)
  li a2, %(Y_LOC)d
  jal draw_str
  li a3, %(GREY)d
  lw a0, 4(s0)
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
  addiu sp, sp, -0x30
  sw ra, 0x28(sp)
  sw s0, 0x10(sp)
  sw s1, 0x14(sp)
  sw s2, 0x18(sp)
  sw s3, 0x1c(sp)
  sw s4, 0x20(sp)
; s1 = areas with something still there
  la s0, AREA_0
  move s1, zero
cm_count:
  lw t0, 0(s0)
  nop
  beqz t0, cm_counted
  nop
  jal area_scan
  move a0, s0
  beqz v0, cm_c1
  nop
  addiu s1, s1, 1
cm_c1:
  jal area_next
  move a0, s0
  j cm_count
  move s0, v0
cm_counted:
; s2 = pages
  addiu s2, s1, %(ROWS_M1)d
  srl s2, s2, %(ROWS_SHIFT)d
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
  la a0, S_FROGS
  li a1, %(x_frogs)d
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
; rows of this page: s4 = index among the areas with something still there, s0 = area
cm_rows:
  sll s3, s3, %(ROWS_SHIFT)d
  la s0, AREA_0
  move s4, zero
cm_row:
  lw t0, 0(s0)
  nop
  beqz t0, cm_foot
  nop
  jal area_scan
  move a0, s0
  beqz v0, cm_r_next
  subu t0, s4, s3
  bltz t0, cm_r_skip
  sltiu t1, t0, %(ROWS)d
  beqz t1, cm_foot
  sll t0, t0, 4
  move a0, s0
  jal draw_area
  addiu a1, t0, %(Y_ROW0)d
cm_r_skip:
  addiu s4, s4, 1
cm_r_next:
  jal area_next
  move a0, s0
  j cm_row
  move s0, v0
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
  lw ra, 0x28(sp)
  lw s0, 0x10(sp)
  lw s1, 0x14(sp)
  lw s2, 0x18(sp)
  lw s3, 0x1c(sp)
  lw s4, 0x20(sp)
  jr ra
  addiu sp, sp, 0x30

CODE_END:
''' % dict(globals(), **locals(), ROWS_SHIFT=ROWS.bit_length() - 1, ROWS_M1=ROWS - 1,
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

def build():
    assert ROWS & (ROWS - 1) == 0
    areas = table()
    words, labels = assemble(BASE, source(areas))
    end = max(words) + 4
    assert end <= 0x8007F000, hex(end)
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
             '; Lists every area that still has beans, chocolate frogs or wizard cards to pick up.',
             '; Made by eerie-mods/harry-potter-ps1/tools/collection/build.py', '',
             '[Collection]', 'Type = Gameshark', 'Activation = EndFrame']
    for a in sorted(words):
        lines.append('90%06X %08X' % (a & 0xffffff, words[a]))
    for a, old, new in hk:
        lines.append('90%06X %08X' % (a & 0xffffff, new))
    open(os.path.join(OUT, 'SLUS-01417.cht'), 'w', newline='\n').write('\n'.join(lines) + '\n')
    open(os.path.join(OUT, 'gamesettings_SLUS-01417.ini'), 'w', newline='\n').write('[Patches]\nEnable = Collection\n')
    print('code+data %08X-%08X (%d words), %d areas, %d hooks' % (BASE, max(words) + 4, len(words), len(areas), len(hk)))
    for k in ('coll_item', 'coll_confirm', 'coll_title', 'coll_hud', 'coll_screen', 'coll_main', 'AREA_0'):
        print('  %-12s %08X' % (k, labels[k]))
