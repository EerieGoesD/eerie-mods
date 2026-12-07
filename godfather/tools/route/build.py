"""Route to Marker for The Godfather (PS2, SLUS-21385 / D850707E).

Shows the shortest road route from the player to the red map marker (the one
the player sets on the pause map) as a line of dots on the HUD minimap.

Game data used (all read at run time, nothing is copied into the .pnach):
  Road graph   *(*0x5996F0 + 12) = "MINI" blob: +16 record offset, +20 record
               count, +24.. scales. 16-byte records hold a packed position and
               up to four links (street id, neighbour index); street id 255 = none.
  Red marker   M = *0x5996C8: +20 byte set, +24 x, +28 z.
  Player       *0x5C0734 != 0, P = *0x5C0754, ent = **(P+4) - 4928,
               position = *(ent+108) + 64 (x, y, z).
  Minimap      H = HudMap (a0 of 0x163650), mgr = *(H+992). Markers are 44-byte
               entries at mgr+44+44*i (128): +24 position, +36 def, +40 flags
               (bit0 used, bit1 shown), +41 floor. AddMarker 0x163ee8(H, def, pos,
               floor, 0, 0) returns the index or -1; RemoveMarker 0x163f20(H, i);
               FindDef 0x3b0058(mgr, name).

Each frame (hook on the minimap update call at 0x15FE3C):
  1. decode the road graph into NODES when the blob changes,
  2. when the marker moves: snap it onto the nearest road, set every node's
     distance to "far", seed the two ends of that road piece,
  3. relax the graph 4 passes a frame until nothing changes (shortest
     distance to the marker and the next node towards it, for every node),
  4. snap the player onto the nearest road, walk next[] towards the marker and
     put a dot every SPACING units (dots sit at fixed distances from the
     marker, so they stay put on the road while the player drives),
  5. show the dots with the game's own minimap markers (a copy of the red
     marker's def with the small traffic dot picture).

Usage:
  GF_DUMP=<dump> python build.py        check against the dump, write
                                        ../../RouteToMarker/SLUS-21385_D850707E.pnach
  GF_DUMP=<dump> python build.py live   write live.json for live_write.py
  GF_DUMP=<dump> python build.py test   run the code on the dump with the emulator
"""
import json, math, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "map_collectibles"))
from asm import assemble, hi, lo

CODE = 0x0A0000          # code and names (in the .pnach)
ST = 0x0B0000            # runtime only
NODES = 0x0B1000         # runtime only: 48 bytes a node, at most MAXN
MAXN = 768
DEF = ST + 0x100         # our copy of a minimap def (60 bytes)
ZERO = ST + 0x1F0        # 16 zero bytes, the position handed to AddMarker
SLOTS = ST + 0x200       # minimap marker indexes we own
DOTS = ST + 0x400        # route points: x, z, y, pad
SCR = ST + 0x800         # per minimap entry (128): screen x, y, pushed to the rim, seen this frame
CL = ST + 0x600          # per minimap entry: 1 = the minimap pushed it to the rim
VB = ST + 0x700          # 4 vertices of 32 bytes for one line piece
PL = NODES + 48 * MAXN   # runtime only: pause map route points, 16 bytes a point
PLMAX = 512
SEG = PL + 16 * PLMAX    # runtime only: pause map pieces, 32 bytes: mid x, mid z, dir x, dir z, length
SEGMAX = 110
BARS = SEG + 32 * SEGMAX # runtime only: the bar clips attached this map pass (SEGMAX pointers)

NM = 32                  # route points handed to the minimap
SPACING = 12.0           # most distance between two route points
INF = 1.0e30
DEF_SIZE = 60

# ST fields
F_BLOB, F_N, F_MX, F_MZ, F_MSET, F_SOLVE, F_DIR, F_VALID = 0, 4, 8, 12, 16, 20, 24, 28
F_SU, F_SV, F_MPX, F_MPY, F_MPZ = 32, 36, 40, 44, 48
F_MGR, F_NSLOTS, F_LAST, F_HAVE, F_TZ, F_TW = 56, 60, 64, 68, 72, 76
F_PK, F_PN = 80, 84      # pause map: pieces handed out, pieces built
F_FLAG, F_BARN, F_LASTD = 88, 92, 96            # flag clip, bars attached, last bar depth
F_S, F_OX, F_OZ = 100, 104, 108                 # this map's world -> map scale and offsets
F_FX, F_FZ, F_FOK = 112, 116, 120               # flag spot the route was last made for
F_PPX, F_PPZ = 124, 128                         # player spot: where unused bars are put
F_IDX = 132                                     # the index the map script last asked GetHudMarker for
IMAX = 147              # most map icons the game drew by itself in one open (blip_0..146); 221 froze (#205, #207)
FIT_TRIES = 6           # times the corner tolerance is doubled to fit the route into the bars there are

# node fields
N_X, N_Y, N_Z, N_DIST, N_LEN, N_NB, N_NEXT = 0, 4, 8, 12, 16, 32, 40

STREETMAP = 0x5996F0
MARKER = 0x5996C8
PLAYER_OK = 0x5C0734
PLAYER = 0x5C0754
HUD_UPDATE = 0x163650
ADD_MARKER = 0x163EE8
REMOVE_MARKER = 0x163F20
FIND_DEF = 0x3B0058
HOOKS = [
    (0x15FE3C, 0x0C058D94, "route_frame"),   # jal 0x163650 in the minimap update
    (0x3AF94C, 0xC460001C, "clamp_a"),       # minimap draw: marker outside the circle
    (0x3AFA18, 0x46160001, "clamp_b"),       # minimap draw: marker outside the square
    (0x3AFE00, 0x0040F809, "draw_hook"),     # minimap draw: jalr to the draw call
    (0x2CE05C, 0x0040802D, "pm_idx"),        # GetHudMarker(i): daddu s0,v0,zero (s0 = i)
    (0x2CE0A4, 0x0C160BF8, "pm_none"),       # GetHudMarker: jal 0x582FE0 (undefined), no marker
    (0x2CE114, 0x0C160BF8, "pm_none"),       # GetHudMarker: jal 0x582FE0 (undefined), not a mission marker
    (0x44D95C, 0x0C1125A2, "pm_attach"),     # attachMovie: jal 0x449688 right after the clip is placed
    (0x451BD8, 0x0C113BE8, "pm_set"),        # clip set-property (vtable slot 9): jal 0x44EFA0
    (0x44DD04, 0x0C115F94, "pm_remove"),     # removeMovieClip: jal 0x457E50 (a1 = the clip)
]
# Pause map (maps.swf). The script asks GetHudMarker(i) for i < 128 and attaches
# "blip_" + type into map_frame.map_data.lvl_mission at x = getPosX(posX), y =
# getPosY(posZ), scaled by blipScale (50 small map, 120 zoomed). getPosX:
# small map (x * MACRO_SCALE + MACRO_OFFSET_X) * 84 / 100, zoomed x * MICRO_SCALE +
# MICRO_OFFSET_X (the script's own constants). Each route piece is handed out as
# a type 10 marker (blip_10: the red square with the black X, which the game only
# uses for the player's own flag in lvl_flag and in the legend); when it is
# attached in lvl_mission, its matrix turns it into a bar along the piece and its
# colour transform makes it solid purple. Bars are handed out until the map holds IMAX
# icons (the most the game was seen drawing by itself; 221 froze it, #205/#207), at most
# SEGMAX; unused ones sit at the player with a zero matrix. When the route has more pieces
# than there are bars, its corners are dropped more loosely until it fits (pm_fit), so the route can change while the
# map is open: the map only tells the game about its flag when it closes. A placed
# flag pulses (the script's pulse sets its _xscale every frame through the clip
# set-property call); on that call the route is solved again to the flag's spot
# and every bar is rewritten. Removing the flag (removeMovieClip) hides the bars.
# Clip colour transform: +36 multiply, +52 add, 4 floats each in the order
# alpha, red, green, blue.
TYPE_ROUTE = 10
MACRO_S, MACRO_OX, MACRO_OZ, MACRO_FLASH = 0.08347000181674957, 317.3955993652344, 260.19891357421875, 0.84
MICRO_S, MICRO_OX, MICRO_OZ = 0.3391999900341034, 1241.48095703125, 995.125
CLIP_VT = 0x5B9DD0       # vtable of a placed clip
PM_WIDTH = 4.0           # bar width, map units (about screen pixels)
PM_MUL = (1.0, 0.0, 0.0, 0.0)                   # A, R, G, B: keep alpha, drop the clip's colour
PM_ADD = (0.0, 180 / 255.0, 40 / 255.0, 1.0)   # A, R, G, B added: the minimap line's purple
AREA_END = 0x0BD000      # end of the runtime area
PM_TOL = 1.5             # a corner closer than this to the straight line is dropped
# a solid white texel of hud001 (inside the minimap's white disc, texel 56, 61), UV x 4096
U_SOLID, V_SOLID = 904, 984
COLOUR = 0xFF7F145A      # line colour R, G, B, A bytes 5a 14 7f ff (RGB 0x80 = full, alpha 0xff like the game's own defs): vivid purple
HALF_WIDTH = 3.0         # half the line's width, in minimap units (the red X is 24 wide)

MINI = 0x494E494D


def fbits(v):
    return struct.unpack("<I", struct.pack("<f", v))[0]


def lif(freg, v, tmp="at"):
    b = fbits(v)
    s = "  lui %s,0x%x\n" % (tmp, b >> 16)
    if b & 0xFFFF:
        s += "  ori %s,%s,0x%x\n" % (tmp, tmp, b & 0xFFFF)
    return s + "  mtc1 %s,%s\n" % (tmp, freg)


def li(reg, v):
    v &= 0xFFFFFFFF
    if v < 0x10000:
        return "  ori %s,zero,0x%x\n" % (reg, v)
    s = "  lui %s,0x%x\n" % (reg, v >> 16)
    if v & 0xFFFF:
        s += "  ori %s,%s,0x%x\n" % (reg, reg, v & 0xFFFF)
    return s


def node_addr(dst, idx, tmp):
    """dst = NODES + idx*48 (s5 = NODES)."""
    return ("  sll %s,%s,5\n  sll %s,%s,4\n  addu %s,%s,%s\n  addu %s,%s,s5\n"
            % (dst, idx, tmp, idx, dst, dst, tmp, dst, dst))


def ptr_check(reg, fail):
    """Go to fail unless 0x100000 <= reg < 0x2000000 and reg is word aligned."""
    return ("  lui t9,0x10\n  sltu t8,%s,t9\n  bne t8,zero,%s\n  nop\n"
            "  lui t9,0x200\n  sltu t8,%s,t9\n  beq t8,zero,%s\n  nop\n"
            "  andi t8,%s,3\n  bne t8,zero,%s\n  nop\n" % (reg, fail, reg, fail, reg, fail))


def words(label, text):
    raw = text + b"\0"
    raw += bytes(-len(raw) % 4)
    return label + ":\n" + "".join("  .word 0x%08x\n" % struct.unpack_from("<I", raw, i)[0]
                                   for i in range(0, len(raw), 4))


SRC = f"""
; ================= per frame, in place of jal 0x163650 (a0 = HudMap)
route_frame:
  addiu sp,sp,-176
  sd ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  sq s3,64(sp)
  sq s4,80(sp)
  sq s5,96(sp)
  sq s6,112(sp)
  sq s7,128(sp)
  swc1 $f20,144(sp)
  swc1 $f21,148(sp)
  daddu s6,a0,zero
  jal {HUD_UPDATE}
  nop
  lui s7,{hi(ST)}
  addiu s7,s7,{lo(ST)}
  lui s5,{hi(NODES)}
  addiu s5,s5,{lo(NODES)}
  lui t0,{hi(STREETMAP)}
  lw t0,{lo(STREETMAP)}(t0)
{ptr_check("t0", "rf_off")}
  lw s0,12(t0)
{ptr_check("s0", "rf_off")}
  lw t1,0(s0)
{li("t2", MINI)}
  bne t1,t2,rf_off
  nop
  lw s4,20(s0)
  blez s4,rf_off
  nop
  slti t1,s4,{MAXN + 1}
  beq t1,zero,rf_off
  nop
  lw t1,{F_BLOB}(s7)
  bne t1,s0,rf_dec
  nop
  lw t1,{F_N}(s7)
  beq t1,s4,rf_mark
  nop
rf_dec:
  daddu a0,s0,zero
  jal decode
  daddu a1,s4,zero
  sw s0,{F_BLOB}(s7)
  sw s4,{F_N}(s7)
  sw zero,{F_MSET}(s7)
rf_mark:
  lui t0,{hi(MARKER)}
  lw t0,{lo(MARKER)}(t0)
{ptr_check("t0", "rf_off")}
  lbu t1,20(t0)
  beq t1,zero,rf_off
  nop
  lwc1 $f12,24(t0)
  lwc1 $f13,28(t0)
  lw t1,{F_MSET}(s7)
  beq t1,zero,rf_seed
  nop
  lwc1 $f0,{F_MX}(s7)
  c.eq.s $f0,$f12
  bc1f rf_seed
  nop
  lwc1 $f0,{F_MZ}(s7)
  c.eq.s $f0,$f13
  bc1t rf_solve
  nop
rf_seed:
  swc1 $f12,{F_MX}(s7)
  swc1 $f13,{F_MZ}(s7)
  addiu t1,zero,1
  sw t1,{F_MSET}(s7)
  sw zero,{F_VALID}(s7)
  sw zero,{F_SOLVE}(s7)
  jal nearest_edge
  nop
  bltz v0,rf_hide
  nop
  sw v0,{F_SU}(s7)
  sw v1,{F_SV}(s7)
  swc1 $f2,{F_MPX}(s7)
  swc1 $f4,{F_MPY}(s7)
  swc1 $f3,{F_MPZ}(s7)
{lif("$f5", INF)}
  daddu t0,s5,zero
  daddu t1,s4,zero
  ori t2,zero,0xffff
rf_init:
  swc1 $f5,{N_DIST}(t0)
  sh t2,{N_NEXT}(t0)
  addiu t1,t1,-1
  bne t1,zero,rf_init
  addiu t0,t0,48
{node_addr("t0", "v0", "t1")}
  mul.s $f5,$f0,$f1
  swc1 $f5,{N_DIST}(t0)
{node_addr("t0", "v1", "t1")}
{lif("$f5", 1.0)}
  sub.s $f5,$f5,$f0
  mul.s $f5,$f5,$f1
  swc1 $f5,{N_DIST}(t0)
  addiu t1,zero,1
  sw t1,{F_SOLVE}(s7)
rf_solve:
  lw t1,{F_SOLVE}(s7)
  beq t1,zero,rf_ready
  nop
  addiu s0,zero,4
rf_sweep:
  lw a0,{F_DIR}(s7)
  xori t1,a0,1
  jal sweep
  sw t1,{F_DIR}(s7)
  beq v0,zero,rf_solved
  nop
  addiu s0,s0,-1
  bne s0,zero,rf_sweep
  nop
  beq zero,zero,rf_ready
  nop
rf_solved:
  sw zero,{F_SOLVE}(s7)
  addiu t1,zero,1
  sw t1,{F_VALID}(s7)
rf_ready:
  lw t1,{F_VALID}(s7)
  beq t1,zero,rf_hide
  nop
  jal player_pos
  nop
  beq v0,zero,rf_hide
  nop
  addiu a1,zero,{NM}
  lui a2,{hi(DOTS)}
  addiu a2,a2,{lo(DOTS)}
{lif("$f15", SPACING)}
  jal make_dots
  nop
  beq zero,zero,rf_show
  daddu s1,v0,zero
rf_hide:
  daddu s1,zero,zero
rf_show:
  jal show
  nop
  beq zero,zero,rf_out
  nop
rf_off:
  sw zero,{F_MSET}(s7)
  sw zero,{F_VALID}(s7)
  sw zero,{F_SOLVE}(s7)
  jal remove_all
  nop
rf_out:
  ld ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  lq s3,64(sp)
  lq s4,80(sp)
  lq s5,96(sp)
  lq s6,112(sp)
  lq s7,128(sp)
  lwc1 $f20,144(sp)
  lwc1 $f21,148(sp)
  jr ra
  addiu sp,sp,176

; ================= decode the road graph (a0 = blob, a1 = count)
decode:
  daddu v1,ra,zero
  lw t0,16(a0)
  addu t0,t0,a0
  lwc1 $f8,24(a0)
  lwc1 $f9,28(a0)
  lwc1 $f10,32(a0)
  daddu t1,s5,zero
  daddu t2,zero,zero
dec_loop:
  lw t3,0(t0)
  lw t4,4(t0)
  lw t5,8(t0)
  lw t6,12(t0)
  sra t7,t3,14
  mtc1 t7,$f0
  cvt.s.w $f0,$f0
  mul.s $f0,$f0,$f8
  swc1 $f0,{N_X}(t1)
  sll t7,t3,18
  sra t7,t7,20
  mtc1 t7,$f0
  cvt.s.w $f0,$f0
  mul.s $f0,$f0,$f9
  swc1 $f0,{N_Y}(t1)
  sll t7,t3,30
  srl t8,t4,2
  lui t9,0x3fff
  ori t9,t9,0xc000
  and t8,t8,t9
  or t7,t7,t8
  sra t7,t7,14
  mtc1 t7,$f0
  cvt.s.w $f0,$f0
  mul.s $f0,$f0,$f10
  swc1 $f0,{N_Z}(t1)
  andi t7,t4,0xff
  srl t8,t5,22
  jal dec_link
  addiu a2,t1,{N_NB}
  srl t7,t5,14
  andi t7,t7,0xff
  srl t8,t5,4
  andi t8,t8,0x3ff
  jal dec_link
  addiu a2,t1,{N_NB + 2}
  andi t7,t5,0xf
  sll t7,t7,4
  srl t8,t6,28
  or t7,t7,t8
  srl t8,t6,18
  andi t8,t8,0x3ff
  jal dec_link
  addiu a2,t1,{N_NB + 4}
  srl t7,t6,10
  andi t7,t7,0xff
  andi t8,t6,0x3ff
  jal dec_link
  addiu a2,t1,{N_NB + 6}
  addiu t0,t0,16
  addiu t1,t1,48
  addiu t2,t2,1
  bne t2,a1,dec_loop
  nop
  ; lengths of every link, flat (x, z)
  daddu t1,s5,zero
  daddu t2,zero,zero
len_u:
  lwc1 $f5,{N_X}(t1)
  lwc1 $f6,{N_Z}(t1)
  daddu t3,zero,zero
len_k:
  addu t4,t1,t3
  lhu t5,{N_NB}(t4)
  ori t6,zero,0xffff
  mtc1 zero,$f0
  beq t5,t6,len_put
  nop
{node_addr("t6", "t5", "t7")}
  lwc1 $f1,{N_X}(t6)
  sub.s $f1,$f1,$f5
  lwc1 $f2,{N_Z}(t6)
  sub.s $f2,$f2,$f6
  mul.s $f1,$f1,$f1
  mul.s $f2,$f2,$f2
  add.s $f1,$f1,$f2
  sqrt.s $f0,$f1
len_put:
  addu t4,t4,t3
  swc1 $f0,{N_LEN}(t4)
  addiu t3,t3,2
  slti t4,t3,8
  bne t4,zero,len_k
  nop
  addiu t1,t1,48
  addiu t2,t2,1
  bne t2,a1,len_u
  nop
  jr v1
  nop
; one link: t7 = street id, t8 = neighbour index, a2 = where (u16); no link = 0xffff
dec_link:
  xori t7,t7,255
  sltu t7,zero,t7
  sltu t9,t8,a1
  and t7,t7,t9
  ori t9,zero,0xffff
  movz t8,t9,t7
  jr ra
  sh t8,0(a2)

; ================= nearest road piece to (f12, f13)
; out: v0 = u, v1 = v (u < v), f0 = t (0..1 from u), f1 = length,
;      f2 = x, f3 = z, f4 = y of the point on the road; v0 = -1 if none
nearest_edge:
{lif("$f14", INF)}
  addiu v0,zero,-1
  daddu t0,zero,zero
  daddu t1,s5,zero
ne_u:
  lwc1 $f5,{N_X}(t1)
  lwc1 $f6,{N_Z}(t1)
  sub.s $f7,$f12,$f5
  sub.s $f8,$f13,$f6
  daddu t2,zero,zero
ne_k:
  addu t3,t1,t2
  lhu t4,{N_NB}(t3)
  ori t5,zero,0xffff
  beq t4,t5,ne_next
  nop
  sltu t5,t0,t4
  beq t5,zero,ne_next
  nop
  addu t7,t3,t2
  lwc1 $f9,{N_LEN}(t7)
  mtc1 zero,$f16
  c.le.s $f9,$f16
  bc1t ne_next
  nop
{node_addr("t6", "t4", "t7")}
  lwc1 $f10,{N_X}(t6)
  sub.s $f10,$f10,$f5
  lwc1 $f11,{N_Z}(t6)
  sub.s $f11,$f11,$f6
  mul.s $f15,$f7,$f10
  mul.s $f16,$f8,$f11
  add.s $f15,$f15,$f16
  mul.s $f16,$f9,$f9
  div.s $f15,$f15,$f16
  mtc1 zero,$f16
  c.lt.s $f15,$f16
  bc1f ne_t1
  nop
  mov.s $f15,$f16
ne_t1:
{lif("$f16", 1.0)}
  c.lt.s $f16,$f15
  bc1f ne_t2
  nop
  mov.s $f15,$f16
ne_t2:
  mul.s $f16,$f15,$f10
  sub.s $f16,$f7,$f16
  mul.s $f17,$f15,$f11
  sub.s $f17,$f8,$f17
  mul.s $f16,$f16,$f16
  mul.s $f17,$f17,$f17
  add.s $f16,$f16,$f17
  c.lt.s $f16,$f14
  bc1f ne_next
  nop
  mov.s $f14,$f16
  daddu v0,t0,zero
  daddu v1,t4,zero
  mov.s $f0,$f15
  mov.s $f1,$f9
ne_next:
  addiu t2,t2,2
  slti t3,t2,8
  bne t3,zero,ne_k
  nop
  addiu t0,t0,1
  bne t0,s4,ne_u
  addiu t1,t1,48
  bltz v0,ne_out
  nop
{node_addr("t1", "v0", "t7")}
{node_addr("t6", "v1", "t7")}
  lwc1 $f5,{N_X}(t1)
  lwc1 $f6,{N_X}(t6)
  sub.s $f6,$f6,$f5
  mul.s $f6,$f6,$f0
  add.s $f2,$f5,$f6
  lwc1 $f5,{N_Z}(t1)
  lwc1 $f6,{N_Z}(t6)
  sub.s $f6,$f6,$f5
  mul.s $f6,$f6,$f0
  add.s $f3,$f5,$f6
  lwc1 $f5,{N_Y}(t1)
  lwc1 $f6,{N_Y}(t6)
  sub.s $f6,$f6,$f5
  mul.s $f6,$f6,$f0
  add.s $f4,$f5,$f6
ne_out:
  jr ra
  nop

; ================= one relaxation pass (a0 = 0 forwards, 1 backwards); v0 = 1 if changed
sweep:
  daddu v0,zero,zero
{lif("$f14", INF)}
  daddu t8,s4,zero
  daddu t0,zero,zero
  daddu t1,s5,zero
  addiu t7,zero,1
  addiu t9,zero,48
  beq a0,zero,sw_u
  nop
  addiu t0,s4,-1
{node_addr("t1", "t0", "t2")}
  addiu t7,zero,-1
  addiu t9,zero,-48
sw_u:
  lwc1 $f0,{N_DIST}(t1)
  c.lt.s $f0,$f14
  bc1f sw_next
  nop
  daddu t2,zero,zero
sw_k:
  addu t3,t1,t2
  lhu t4,{N_NB}(t3)
  ori t5,zero,0xffff
  beq t4,t5,sw_knext
  nop
  addu t5,t3,t2
  lwc1 $f1,{N_LEN}(t5)
  add.s $f1,$f0,$f1
{node_addr("t6", "t4", "t5")}
  lwc1 $f2,{N_DIST}(t6)
  c.lt.s $f1,$f2
  bc1f sw_knext
  nop
  swc1 $f1,{N_DIST}(t6)
  sh t0,{N_NEXT}(t6)
  addiu v0,zero,1
sw_knext:
  addiu t2,t2,2
  slti t3,t2,8
  bne t3,zero,sw_k
  nop
sw_next:
  addu t0,t0,t7
  addu t1,t1,t9
  addiu t8,t8,-1
  bne t8,zero,sw_u
  nop
  jr ra
  nop

; ================= player position: v0 = 1 and f12 = x, f13 = z, or v0 = 0
player_pos:
  daddu v0,zero,zero
  lui t0,{hi(PLAYER_OK)}
  lw t0,{lo(PLAYER_OK)}(t0)
  beq t0,zero,pp_out
  nop
  lui t0,{hi(PLAYER)}
  lw t0,{lo(PLAYER)}(t0)
{ptr_check("t0", "pp_out")}
  lw t0,4(t0)
{ptr_check("t0", "pp_out")}
  lw t0,0(t0)
{ptr_check("t0", "pp_out")}
  addiu t0,t0,-4928
  lw t0,108(t0)
{ptr_check("t0", "pp_out")}
  lwc1 $f12,64(t0)
  lwc1 $f13,72(t0)
  addiu v0,zero,1
pp_out:
  jr ra
  nop

; ================= dots along the route from (f12, f13)
; a1 = most dots, a2 = out (16 bytes a dot: x, z, y), f15 = spacing; v0 = dots
make_dots:
  addiu sp,sp,-48
  sd ra,0(sp)
  sd a1,8(sp)
  sd a2,16(sp)
  swc1 $f15,24(sp)
  jal nearest_edge
  nop
  ld a1,8(sp)
  ld a2,16(sp)
  lwc1 $f15,24(sp)
  bltz v0,md_none
  nop
  lw t0,{F_SU}(s7)
  bne v0,t0,md_diff
  nop
  lw t0,{F_SV}(s7)
  bne v1,t0,md_diff
  nop
  ; on the marker's own road piece: straight to it
  lwc1 $f5,{F_MPX}(s7)
  sub.s $f5,$f5,$f2
  lwc1 $f6,{F_MPZ}(s7)
  sub.s $f6,$f6,$f3
  mul.s $f5,$f5,$f5
  mul.s $f6,$f6,$f6
  add.s $f5,$f5,$f6
  sqrt.s $f8,$f5
  beq zero,zero,md_walk
  ori a0,zero,0xffff
md_diff:
{node_addr("t1", "v0", "t7")}
{node_addr("t2", "v1", "t7")}
  mul.s $f5,$f0,$f1
  lwc1 $f6,{N_DIST}(t1)
  add.s $f5,$f5,$f6
{lif("$f6", 1.0)}
  sub.s $f6,$f6,$f0
  mul.s $f6,$f6,$f1
  lwc1 $f7,{N_DIST}(t2)
  add.s $f6,$f6,$f7
  mov.s $f8,$f5
  daddu a0,v0,zero
  c.lt.s $f6,$f5
  bc1f md_pick
  nop
  mov.s $f8,$f6
  daddu a0,v1,zero
md_pick:
{lif("$f9", INF)}
  c.lt.s $f8,$f9
  bc1f md_none
  nop
md_walk:
  mov.s $f16,$f15
  mov.s $f12,$f2
  mov.s $f13,$f3
  mov.s $f14,$f4
  jal walk
  nop
  beq zero,zero,md_ret
  nop
md_none:
  daddu v0,zero,zero
md_ret:
  ld ra,0(sp)
  jr ra
  addiu sp,sp,48

; walk: a0 = first node (0xffff = straight to the marker point), (f12, f13, f14) =
; start x, z, y, f16 = distance to the first in-between point, f15 = most distance
; between points, a1 = most points, a2 = out. Points: the start, every road corner,
; and in-between points so no two are further apart than f15.
walk:
  daddu v0,zero,zero
  beq a1,zero,wk_out
  nop
  swc1 $f12,0(a2)
  swc1 $f13,4(a2)
  swc1 $f14,8(a2)
  addiu a2,a2,16
  addiu v0,v0,1
  beq v0,a1,wk_out
  nop
  addiu t9,zero,2048
  daddu t0,a0,zero
wk_seg:
  lui t3,1
  beq t0,t3,wk_out
  nop
  ori t2,zero,0xffff
  beq t0,t2,wk_mp
  nop
{node_addr("t4", "t0", "t5")}
  lwc1 $f17,{N_X}(t4)
  lwc1 $f18,{N_Z}(t4)
  lwc1 $f19,{N_Y}(t4)
  beq zero,zero,wk_have
  lhu t0,{N_NEXT}(t4)
wk_mp:
  lwc1 $f17,{F_MPX}(s7)
  lwc1 $f18,{F_MPZ}(s7)
  lwc1 $f19,{F_MPY}(s7)
  lui t0,1
wk_have:
  sub.s $f0,$f17,$f12
  sub.s $f1,$f18,$f13
  sub.s $f2,$f19,$f14
  mul.s $f5,$f0,$f0
  mul.s $f6,$f1,$f1
  add.s $f5,$f5,$f6
  sqrt.s $f3,$f5
wk_dot:
  c.le.s $f16,$f3
  bc1f wk_end
  nop
  div.s $f4,$f16,$f3
  mul.s $f5,$f4,$f0
  add.s $f5,$f5,$f12
  swc1 $f5,0(a2)
  mul.s $f5,$f4,$f1
  add.s $f5,$f5,$f13
  swc1 $f5,4(a2)
  mul.s $f5,$f4,$f2
  add.s $f5,$f5,$f14
  swc1 $f5,8(a2)
  addiu a2,a2,16
  addiu v0,v0,1
  beq v0,a1,wk_out
  add.s $f16,$f16,$f15
  beq zero,zero,wk_dot
  nop
wk_end:
  sub.s $f16,$f16,$f3
  mov.s $f12,$f17
  mov.s $f13,$f18
  mov.s $f14,$f19
  swc1 $f12,0(a2)
  swc1 $f13,4(a2)
  swc1 $f14,8(a2)
  addiu a2,a2,16
  addiu v0,v0,1
  beq v0,a1,wk_out
  mov.s $f16,$f15
  addiu t9,t9,-1
  bne t9,zero,wk_seg
  nop
wk_out:
  jr ra
  nop

; ================= minimap markers: s1 = dots to show, s6 = HudMap
show:
  addiu sp,sp,-16
  sd ra,0(sp)
  lw s0,992(s6)
{ptr_check("s0", "sh_out")}
  lw t0,{F_MGR}(s7)
  beq t0,s0,sh_have
  nop
  sw zero,{F_NSLOTS}(s7)
  sw s0,{F_MGR}(s7)
sh_have:
  ; still ours?
  lw s2,{F_NSLOTS}(s7)
  beq s2,zero,sh_alloc
  nop
  lui s3,{hi(SLOTS)}
  addiu s3,s3,{lo(SLOTS)}
sh_chk:
  lw t0,0(s3)
  addiu t1,zero,44
  mult t0,t0,t1
  addu t0,t0,s0
  lw t1,80(t0)
{li("t2", DEF)}
  bne t1,t2,sh_lost
  nop
  lbu t1,84(t0)
  andi t1,t1,1
  beq t1,zero,sh_lost
  nop
  addiu s2,s2,-1
  bne s2,zero,sh_chk
  addiu s3,s3,4
  beq zero,zero,sh_update
  nop
sh_lost:
  jal remove_all
  nop
sh_alloc:
  beq s1,zero,sh_out
  nop
  ; def: a copy of the red marker's, with the small traffic dot picture
  daddu a0,s0,zero
  lui a1,hi(name_ps)
  jal {FIND_DEF}
  addiu a1,a1,lo(name_ps)
  beq v0,zero,sh_out
  nop
{li("t0", DEF)}
  daddu t1,v0,zero
  addiu t2,zero,{DEF_SIZE}
sh_cp:
  lw t3,0(t1)
  sw t3,0(t0)
  addiu t0,t0,4
  addiu t1,t1,4
  addiu t2,t2,-4
  bne t2,zero,sh_cp
  nop
  daddu a0,s0,zero
  lui a1,hi(name_ct)
  jal {FIND_DEF}
  addiu a1,a1,lo(name_ct)
  beq v0,zero,sh_mask
  nop
{li("t0", DEF)}
  lw t1,12(v0)
  sw t1,12(t0)
  lw t1,16(v0)
  sw t1,16(t0)
  lw t1,20(v0)
  sw t1,20(t0)
  lw t1,24(v0)
  sw t1,24(t0)
sh_mask:
{li("t0", DEF)}
  lw t1,40(t0)
  addiu t2,zero,-1025
  and t1,t1,t2
  sw t1,40(t0)
  lui t1,{fbits(2.0) >> 16}
  sw t1,32(t0)
  sw zero,{F_LAST}(s7)
  daddu s2,zero,zero
  lui s3,{hi(SLOTS)}
  addiu s3,s3,{lo(SLOTS)}
sh_add:
  daddu a0,s6,zero
{li("a1", DEF)}
{li("a2", ZERO)}
  daddu a3,zero,zero
  daddu t0,zero,zero
  jal {ADD_MARKER}
  daddu t1,zero,zero
  bltz v0,sh_added
  nop
  sw v0,0(s3)
  lw t1,{F_LAST}(s7)
  slt t1,t1,v0
  beq t1,zero,sh_notlast
  nop
  sw v0,{F_LAST}(s7)
sh_notlast:
  addiu s3,s3,4
  addiu s2,s2,1
  slti t0,s2,{NM}
  bne t0,zero,sh_add
  nop
sh_added:
  sw s2,{F_NSLOTS}(s7)
sh_update:
  lw s2,{F_NSLOTS}(s7)
  beq s2,zero,sh_out
  nop
  lui s3,{hi(SLOTS)}
  addiu s3,s3,{lo(SLOTS)}
  lui t3,{hi(DOTS)}
  addiu t3,t3,{lo(DOTS)}
  daddu t4,zero,zero
sh_u:
  lw t0,0(s3)
  addiu t1,zero,44
  mult t0,t0,t1
  addu t0,t0,s0
  lbu t1,84(t0)
  slt t2,t4,s1
  beq t2,zero,sh_hidek
  andi t1,t1,0xfd
  lw t2,0(t3)
  sw t2,68(t0)
  lw t2,8(t3)
  sw t2,72(t0)
  lw t2,4(t3)
  sw t2,76(t0)
  ori t1,t1,2
sh_hidek:
  sb t1,84(t0)
  addiu s3,s3,4
  addiu t3,t3,16
  addiu t4,t4,1
  bne t4,s2,sh_u
  nop
sh_out:
  ld ra,0(sp)
  jr ra
  addiu sp,sp,16

; ================= take every dot marker off the minimap (keeps s0, s1)
remove_all:
  addiu sp,sp,-16
  sd ra,0(sp)
  lw s2,{F_NSLOTS}(s7)
  beq s2,zero,ra_clear
  nop
  lw t0,992(s6)
  lw t1,{F_MGR}(s7)
  bne t0,t1,ra_clear
  nop
  lui s3,{hi(SLOTS)}
  addiu s3,s3,{lo(SLOTS)}
ra_l:
  lw t0,0(s3)
  addiu t1,zero,44
  mult t0,t0,t1
  lw t1,{F_MGR}(s7)
  addu t0,t0,t1
  lw t1,80(t0)
{li("t2", DEF)}
  bne t1,t2,ra_skip
  nop
  lbu t1,84(t0)
  andi t1,t1,1
  beq t1,zero,ra_skip
  nop
  daddu a0,s6,zero
  jal {REMOVE_MARKER}
  lw a1,0(s3)
ra_skip:
  addiu s3,s3,4
  addiu s2,s2,-1
  bne s2,zero,ra_l
  nop
ra_clear:
  sw zero,{F_NSLOTS}(s7)
  ld ra,0(sp)
  jr ra
  addiu sp,sp,16

; ================= minimap draw (0x3AF660) hooks. In that loop: s7 = entry index,
; s2 = mgr+80, s3 = 44*index, s0 = def drawn, fp = draw interface (+16 set state,
; +32 draw), a1 = 4 vertices of 32 bytes (x, y, z, w, u16 u, u16 v, 0, rgba, 0).
clamp_a:                     ; in place of lwc1 $f0,28(v1); c.eq.s $f0,$f3 ran in the slot
  lui t9,{hi(CL)}
  addu t9,t9,s7
  addiu t8,zero,1
  sb t8,{lo(CL)}(t9)
  lwc1 $f0,28(v1)
  c.eq.s $f0,$f3
  jr ra
  nop
clamp_b:                     ; in place of sub.s $f0,$f0,$f22
  lui t9,{hi(CL)}
  addu t9,t9,s7
  addiu t8,zero,1
  sb t8,{lo(CL)}(t9)
  jr ra
  sub.s $f0,$f0,$f22
draw_hook:                   ; v0 = draw call, a0 = 4, a1 = vertices, a2 = 4
  lui t9,{hi(CL)}
  addu t9,t9,s7
  lbu t8,{lo(CL)}(t9)
  sb zero,{lo(CL)}(t9)
  addu t7,s2,s3
  lw t7,0(t7)
{li("t6", DEF)}
  bne t7,t6,dh_other
  nop
  ; a route point: keep its place on screen, draw nothing
  sll t7,s7,4
{li("t6", SCR)}
  addu t7,t7,t6
{lif("$f2", 0.5, "t6")}
  lwc1 $f0,0(a1)
  lwc1 $f1,96(a1)
  add.s $f0,$f0,$f1
  mul.s $f0,$f0,$f2
  swc1 $f0,0(t7)
  lwc1 $f0,4(a1)
  lwc1 $f1,100(a1)
  add.s $f0,$f0,$f1
  mul.s $f0,$f0,$f2
  swc1 $f0,4(t7)
  sw t8,8(t7)
  addiu t6,zero,1
  sw t6,12(t7)
{li("t6", ST)}
  addiu t5,zero,1
  sw t5,{F_HAVE}(t6)
  lw t5,8(a1)
  sw t5,{F_TZ}(t6)
  lw t5,12(a1)
  jr ra
  sw t5,{F_TW}(t6)
dh_other:
  ; the first marker after the route points: draw the line first, so it lies under it
{li("t6", ST)}
  lw t5,{F_HAVE}(t6)
  beq t5,zero,dh_go
  nop
  lw t5,{F_LAST}(t6)
  slt t5,t5,s7
  beq t5,zero,dh_go
  nop
  addiu sp,sp,-48
  sd ra,0(sp)
  sd a0,8(sp)
  sd a1,16(sp)
  sd a2,24(sp)
  jal draw_lines
  nop
  lw t0,8(s0)                ; give this marker its own picture back
  beq t0,zero,dh_back
  nop
  lw a1,0(t0)
  lw v0,16(fp)
  jalr ra,v0
  addiu a0,zero,1
dh_back:
  ld ra,0(sp)
  ld a0,8(sp)
  ld a1,16(sp)
  ld a2,24(sp)
  lw v0,32(fp)
  addiu sp,sp,48
dh_go:
  jr v0
  nop

; one line piece between each two route points the minimap placed (not both on the rim)
draw_lines:
  addiu sp,sp,-96
  sd ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  sq s3,64(sp)
{li("s0", ST)}
  sw zero,{F_HAVE}(s0)
{li("t0", DEF)}
  lw t0,8(t0)
  beq t0,zero,dl_clear
  nop
  lw a1,0(t0)
  lw v0,16(fp)
  jalr ra,v0
  addiu a0,zero,1
{li("s3", VB)}
  lw t0,{F_TZ}(s0)
  lw t1,{F_TW}(s0)
  lui t2,hi(colour)
  lw t2,lo(colour)(t2)
  lui t3,hi(uvsolid)
  lw t3,lo(uvsolid)(t3)
  daddu t4,s3,zero
  addiu t5,zero,4
dl_tpl:
  sw t0,8(t4)
  sw t1,12(t4)
  sw t3,16(t4)
  sw zero,20(t4)
  sw t2,24(t4)
  sw zero,28(t4)
  addiu t5,t5,-1
  bne t5,zero,dl_tpl
  addiu t4,t4,32
  lw s1,{F_NSLOTS}(s0)
  addiu s1,s1,-1
  blez s1,dl_clear
  nop
{li("s2", SLOTS)}
dl_k:
  lw t0,0(s2)
  lw t1,4(s2)
  sll t0,t0,4
  sll t1,t1,4
{li("t2", SCR)}
  addu t0,t0,t2
  addu t1,t1,t2
  lw t3,12(t0)
  beq t3,zero,dl_next
  nop
  lw t3,12(t1)
  beq t3,zero,dl_next
  nop
  lw t3,8(t0)
  lw t4,8(t1)
  and t3,t3,t4
  bne t3,zero,dl_next
  nop
  lwc1 $f0,0(t0)
  lwc1 $f1,4(t0)
  lwc1 $f2,0(t1)
  lwc1 $f3,4(t1)
  sub.s $f4,$f2,$f0
  sub.s $f5,$f3,$f1
  mul.s $f6,$f4,$f4
  mul.s $f7,$f5,$f5
  add.s $f6,$f6,$f7
  sqrt.s $f6,$f6
{lif("$f7", 0.01, "t3")}
  c.lt.s $f6,$f7
  bc1t dl_next
  nop
  lui t3,hi(halfw)
  lwc1 $f7,lo(halfw)(t3)
  div.s $f8,$f7,$f6
  mul.s $f9,$f5,$f8
  neg.s $f9,$f9
  mul.s $f10,$f4,$f8
  add.s $f11,$f0,$f9
  swc1 $f11,0(s3)
  add.s $f11,$f1,$f10
  swc1 $f11,4(s3)
  sub.s $f11,$f0,$f9
  swc1 $f11,32(s3)
  sub.s $f11,$f1,$f10
  swc1 $f11,36(s3)
  add.s $f11,$f2,$f9
  swc1 $f11,64(s3)
  add.s $f11,$f3,$f10
  swc1 $f11,68(s3)
  sub.s $f11,$f2,$f9
  swc1 $f11,96(s3)
  sub.s $f11,$f3,$f10
  swc1 $f11,100(s3)
  lw v0,32(fp)
  daddu a1,s3,zero
  addiu a2,zero,4
  jalr ra,v0
  addiu a0,zero,4
dl_next:
  addiu s2,s2,4
  addiu s1,s1,-1
  bne s1,zero,dl_k
  nop
dl_clear:
  lw s1,{F_NSLOTS}(s0)
{li("s2", SLOTS)}
  beq s1,zero,dl_out
  nop
dl_c:
  lw t0,0(s2)
  sll t0,t0,4
{li("t2", SCR)}
  addu t0,t0,t2
  sw zero,12(t0)
  addiu s1,s1,-1
  bne s1,zero,dl_c
  addiu s2,s2,4
dl_out:
  ld ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  lq s3,64(sp)
  jr ra
  addiu sp,sp,96


; ================= pause map
; GetHudMarker(i), in place of daddu s0,v0,zero (v0 = i; the slot ran lw a0,1864(s2))
pm_idx:
  daddu s0,v0,zero
  lui t0,{hi(ST)}
  sw v0,{lo(ST) + F_IDX}(t0)
  bne v0,zero,pi_out
  nop
  addiu sp,sp,-144
  sd ra,0(sp)
  sd a0,8(sp)
  sq s1,16(sp)
  sq s2,32(sp)
  sq s3,48(sp)
  sq s4,64(sp)
  sq s5,80(sp)
  sq s7,96(sp)
{li("s7", ST)}
  sw zero,{F_BARN}(s7)
  ori t0,zero,0xffff
  sw t0,{F_LASTD}(s7)
  sw zero,{F_FOK}(s7)
  sw zero,{F_PPX}(s7)
  sw zero,{F_PPZ}(s7)
  jal pm_build
  nop
  ld ra,0(sp)
  ld a0,8(sp)
  lq s1,16(sp)
  lq s2,32(sp)
  lq s3,48(sp)
  lq s4,64(sp)
  lq s5,80(sp)
  lq s7,96(sp)
  addiu sp,sp,144
pi_out:
  jr ra
  nop

; build the pieces: the whole route from the player to the marker, corners only
pm_build:
  addiu sp,sp,-16
  sd ra,0(sp)
{li("s7", ST)}
{li("s5", NODES)}
  sw zero,{F_PN}(s7)
  sw zero,{F_PK}(s7)
  jal player_pos
  nop
  beq v0,zero,pb_out
  nop
  swc1 $f12,{F_PPX}(s7)
  swc1 $f13,{F_PPZ}(s7)
  lw t0,{F_VALID}(s7)
  beq t0,zero,pb_out
  nop
  lw s4,{F_N}(s7)
  blez s4,pb_out
  nop
  addiu a1,zero,{PLMAX}
{li("a2", PL)}
{lif("$f15", 1.0e20)}
  jal make_dots
  nop
  slti t0,v0,2
  bne t0,zero,pb_out
  nop
  ; drop corners that lie on the straight line between their neighbours
{li("s1", PL)}
  addiu s2,zero,1            ; points kept
  addiu s3,zero,1            ; i
  addiu t9,v0,-1             ; last index
pb_simp:
  slt t0,s3,t9
  beq t0,zero,pb_last
  nop
  addiu t0,s2,-1
  sll t0,t0,4
  addu t0,t0,s1              ; A = last kept
  sll t1,s3,4
  addu t1,t1,s1              ; B = point i
  addiu t2,t1,16             ; C = point i+1
  lwc1 $f0,0(t0)
  lwc1 $f1,4(t0)
  lwc1 $f2,0(t1)
  sub.s $f2,$f2,$f0
  lwc1 $f3,4(t1)
  sub.s $f3,$f3,$f1
  lwc1 $f4,0(t2)
  sub.s $f4,$f4,$f0
  lwc1 $f5,4(t2)
  sub.s $f5,$f5,$f1
  mul.s $f6,$f2,$f5
  mul.s $f7,$f3,$f4
  sub.s $f6,$f6,$f7
  abs.s $f6,$f6              ; |AB x AC|
  mul.s $f7,$f4,$f4
  mul.s $f8,$f5,$f5
  add.s $f7,$f7,$f8
  sqrt.s $f7,$f7             ; |AC|
  lui t3,hi(pm_tol)
  lwc1 $f8,lo(pm_tol)(t3)
  mul.s $f7,$f7,$f8
  c.lt.s $f7,$f6
  bc1f pb_skip
  nop
  sll t0,s2,4
  addu t0,t0,s1
  lw t3,0(t1)
  sw t3,0(t0)
  lw t3,4(t1)
  sw t3,4(t0)
  addiu s2,s2,1
pb_skip:
  beq zero,zero,pb_simp
  addiu s3,s3,1
pb_last:
  sll t1,t9,4
  addu t1,t1,s1
  sll t0,s2,4
  addu t0,t0,s1
  lw t3,0(t1)
  sw t3,0(t0)
  lw t3,4(t1)
  sw t3,4(t0)
  addiu s2,s2,1
  ; step k so that at most SEGMAX pieces are made
  addiu t9,s2,-1             ; last index
  addiu t0,zero,{SEGMAX}
  addiu t1,t9,{SEGMAX - 1}
  div t1,t0
  mflo s3                    ; k = ceil(last / SEGMAX)
  daddu t4,zero,zero         ; j
{li("t5", SEG)}
  daddu t6,zero,zero         ; pieces
pb_seg:
  slt t0,t4,t9
  beq t0,zero,pb_done
  nop
  addu t7,t4,s3
  slt t0,t9,t7
  movn t7,t9,t0              ; next = min(j + k, last)
  sll t0,t4,4
  addu t0,t0,s1
  sll t1,t7,4
  addu t1,t1,s1
  daddu t4,t7,zero
  lwc1 $f0,0(t0)
  lwc1 $f1,4(t0)
  lwc1 $f2,0(t1)
  lwc1 $f3,4(t1)
  sub.s $f4,$f2,$f0
  sub.s $f5,$f3,$f1
  mul.s $f6,$f4,$f4
  mul.s $f7,$f5,$f5
  add.s $f6,$f6,$f7
  sqrt.s $f6,$f6
{lif("$f7", 0.5, "t0")}
  c.lt.s $f6,$f7
  bc1t pb_seg
  nop
  add.s $f8,$f0,$f2
{lif("$f7", 0.5, "t0")}
  mul.s $f8,$f8,$f7
  swc1 $f8,0(t5)
  add.s $f8,$f1,$f3
  mul.s $f8,$f8,$f7
  swc1 $f8,4(t5)
  div.s $f8,$f4,$f6
  swc1 $f8,8(t5)
  div.s $f8,$f5,$f6
  swc1 $f8,12(t5)
  swc1 $f6,16(t5)
  addiu t5,t5,32
  addiu t6,t6,1
  slti t0,t6,{SEGMAX}
  bne t0,zero,pb_seg
  nop
pb_done:
  sw t6,{F_PN}(s7)
pb_out:
  ld ra,0(sp)
  jr ra
  addiu sp,sp,16

; GetHudMarker, in place of jal 0x582FE0 (return undefined): hand out the next bar,
; at its piece's middle, or at the player when the route has fewer pieces
pm_none:
{li("t0", ST)}
  lw t2,{F_IDX}(t0)
  sltiu t3,t2,{IMAX}         ; never more map icons than the game was seen drawing (#208)
  beq t3,zero,pn_undef
  lw t1,{F_PK}(t0)
  bne t1,zero,pn_go
  nop
  ; first bar of this open: fit the route into the bars this map can take
  addiu sp,sp,-48
  sd ra,0(sp)
  sd a0,8(sp)
  sd a1,16(sp)
  sd a2,24(sp)
  sd a3,32(sp)
  addiu a0,zero,{IMAX}
  subu a0,a0,t2
  sltiu t3,a0,{SEGMAX + 1}
  bne t3,zero,pn_lim
  nop
  addiu a0,zero,{SEGMAX}
pn_lim:
  jal pm_fit
  nop
  ld ra,0(sp)
  ld a0,8(sp)
  ld a1,16(sp)
  ld a2,24(sp)
  ld a3,32(sp)
  addiu sp,sp,48
{li("t0", ST)}
  lw t1,{F_PK}(t0)
pn_go:
  sltiu t3,t1,{SEGMAX}
  beq t3,zero,pn_undef
  addiu t2,t1,1
  sw t2,{F_PK}(t0)
  lwc1 $f12,{F_PPX}(t0)
  lwc1 $f13,{F_PPZ}(t0)
  lw t2,{F_PN}(t0)
  sltu t3,t1,t2
  beq t3,zero,pn_obj
  sll t1,t1,5
{li("t2", SEG)}
  addu t1,t1,t2
  lwc1 $f12,0(t1)
  lwc1 $f13,4(t1)
pn_obj:
  j 0x2CDF00                 ; {{type, posX, posZ}}, returns to GetHudMarker's own exit
  addiu a0,zero,{TYPE_ROUTE}
pn_undef:
  j 0x582FE0
  nop

; attachMovie, in place of jal 0x449688 (the slot ran lw a0,..): s0 = the new clip or 0,
; 32(sp) of the caller = the symbol name (a game string, text at +8)
pm_attach:
  daddu v1,a0,zero
  beq s0,zero,pa_ret
  nop
{ptr_check("s0", "pa_ret")}
  lw t0,4(s0)
{li("t1", CLIP_VT)}
  bne t0,t1,pa_ret
  nop
  lw t0,32(sp)
{ptr_check("t0", "pa_ret")}
  lw t1,8(t0)
{li("t2", 0x70696C62)}
  bne t1,t2,pa_ret           ; "blip"
  nop
  lw t1,12(t0)
{li("t2", 0x0030315F)}
  bne t1,t2,pa_ret           ; "_10"
  nop
  lw t0,68(s0)
{ptr_check("t0", "pa_ret")}
  lw t0,8(t0)
{ptr_check("t0", "pa_ret")}
  lw t1,8(t0)
{li("t2", 0x5F6C766C)}
  bne t1,t2,pa_ret           ; "lvl_"
  nop
  addiu sp,sp,-64
  sd ra,0(sp)
  sd v1,8(sp)
  sq s7,16(sp)
  sq s1,32(sp)
{li("s7", ST)}
  lw t1,12(t0)
{li("t2", 0x67616C66)}
  bne t1,t2,pa_mission       ; "flag": the player's flag in lvl_flag
  nop
  lbu t1,16(t0)
  bne t1,zero,pa_out
  nop
  ; a new flag: the old route goes until it is placed
  sw s0,{F_FLAG}(s7)
  sw zero,{F_FOK}(s7)
  sw zero,{F_PN}(s7)
  jal pm_allbars
  nop
  beq zero,zero,pa_out
  nop
pa_mission:
{li("t2", 0x7373696D)}
  bne t1,t2,pa_out           ; "miss"
  nop
  lw t1,16(t0)
{li("t2", 0x006E6F69)}
  bne t1,t2,pa_out           ; "ion"
  nop
  ; a new pass of the map's blips starts again at a lower depth
  lhu t1,84(s0)
  lw t2,{F_LASTD}(s7)
  sw t1,{F_LASTD}(s7)
  sltu t3,t2,t1
  bne t3,zero,pa_same
  nop
  sw zero,{F_BARN}(s7)
pa_same:
  ; small map (blipScale 50) or zoomed (120)
  lwc1 $f0,12(s0)
{lif("$f1", 0.85, "t0")}
  c.lt.s $f0,$f1
  bc1f pa_micro
  nop
{lif("$f10", MACRO_S * MACRO_FLASH, "t0")}
{lif("$f11", MACRO_OX * MACRO_FLASH, "t0")}
{lif("$f12", MACRO_OZ * MACRO_FLASH, "t0")}
  beq zero,zero,pa_mode
  nop
pa_micro:
{lif("$f10", MICRO_S, "t0")}
{lif("$f11", MICRO_OX, "t0")}
{lif("$f12", MICRO_OZ, "t0")}
pa_mode:
  swc1 $f10,{F_S}(s7)
  swc1 $f11,{F_OX}(s7)
  swc1 $f12,{F_OZ}(s7)
  lw s1,{F_BARN}(s7)
  sltiu t0,s1,{SEGMAX}
  beq t0,zero,pa_out
  addiu t0,s1,1
  sw t0,{F_BARN}(s7)
  sll t0,s1,2
{li("t1", BARS)}
  addu t0,t0,t1
  sw s0,0(t0)
  ; colour: multiply, then add (alpha, red, green, blue)
  lui t0,hi(pm_mul)
  addiu t0,t0,lo(pm_mul)
  addiu t1,zero,32
  daddu t2,s0,zero
pa_cx:
  lw t3,0(t0)
  sw t3,36(t2)
  addiu t0,t0,4
  addiu t1,t1,-4
  bne t1,zero,pa_cx
  addiu t2,t2,4
  daddu a0,s0,zero
  jal pm_bar
  daddu a1,s1,zero
pa_out:
  ld ra,0(sp)
  ld v1,8(sp)
  lq s7,16(sp)
  lq s1,32(sp)
  addiu sp,sp,64
pa_ret:
  daddu a0,v1,zero
  j 0x449688
  nop

; one bar: a0 = clip, a1 = bar number; along piece a1, or zero size when there is none
pm_bar:
{li("t9", ST)}
  lw t0,{F_PN}(t9)
  sltu t0,a1,t0
  bne t0,zero,pr_piece
  nop
  sw zero,12(a0)
  sw zero,16(a0)
  sw zero,20(a0)
  jr ra
  sw zero,24(a0)
pr_piece:
  sll t5,a1,5
{li("t0", SEG)}
  addu t5,t5,t0
  lwc1 $f10,{F_S}(t9)
  lwc1 $f0,0(t5)
  mul.s $f0,$f0,$f10
  lwc1 $f1,{F_OX}(t9)
  add.s $f0,$f0,$f1
  swc1 $f0,28(a0)            ; x on the map
  lwc1 $f0,4(t5)
  mul.s $f0,$f0,$f10
  lwc1 $f1,{F_OZ}(t9)
  add.s $f0,$f0,$f1
  swc1 $f0,32(a0)            ; y on the map
  lui t0,hi(pm_w)
  lwc1 $f6,lo(pm_w)(t0)
  lwc1 $f4,16(t5)
  mul.s $f4,$f4,$f10
  add.s $f4,$f4,$f6          ; length on the map + one width (the ends overlap)
{lif("$f7", 0.1, "t0")}
  mul.s $f4,$f4,$f7          ; / 10, the square's width
{lif("$f7", 1.0 / 12.0, "t0")}
  mul.s $f6,$f6,$f7          ; / 12, the square's height
  lwc1 $f0,8(t5)
  lwc1 $f1,12(t5)
  mul.s $f7,$f0,$f4
  swc1 $f7,12(a0)            ; a
  mul.s $f7,$f1,$f4
  swc1 $f7,16(a0)            ; b
  mul.s $f7,$f1,$f6
  neg.s $f7,$f7
  swc1 $f7,20(a0)            ; c
  mul.s $f7,$f0,$f6
  jr ra
  swc1 $f7,24(a0)            ; d

; rewrite every bar attached this pass (keeps s-registers but s7)
pm_allbars:
  addiu sp,sp,-48
  sd ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
{li("s7", ST)}
  daddu s1,zero,zero
pab_k:
  lw t0,{F_BARN}(s7)
  slt t0,s1,t0
  beq t0,zero,pab_out
  nop
  sll t0,s1,2
{li("t1", BARS)}
  addu t0,t0,t1
  lw a0,0(t0)
{ptr_check("a0", "pab_next")}
  lw t0,4(a0)
{li("t1", CLIP_VT)}
  bne t0,t1,pab_next
  nop
  jal pm_bar
  daddu a1,s1,zero
pab_next:
  beq zero,zero,pab_k
  addiu s1,s1,1
pab_out:
  ld ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  jr ra
  addiu sp,sp,48

; clip set-property, in place of jal 0x44EFA0 (a0 = clip, a1 = name, a2 = value; the
; slot ran daddu a2,a3,zero). Runs for every property set: the first test is cheap.
pm_set:
  lui t0,{hi(ST)}
  lw t1,{lo(ST) + F_FLAG}(t0)
  bne a0,t1,ps_go
  nop
  lw t1,0(a1)
{ptr_check("t1", "ps_go")}
  lw t2,8(t1)
{li("t3", 0x6373785F)}
  bne t2,t3,ps_go            ; "_xsc"
  nop
  lw t2,12(t1)
{li("t3", 0x00656C61)}
  bne t2,t3,ps_go            ; "ale": the placed flag's pulse, every frame
  nop
  addiu sp,sp,-160
  sd ra,0(sp)
  sd a0,8(sp)
  sd a1,16(sp)
  sd a2,24(sp)
  sd a3,32(sp)
  sq s1,48(sp)
  sq s2,64(sp)
  sq s3,80(sp)
  sq s4,96(sp)
  sq s5,112(sp)
  sq s7,128(sp)
  jal pm_flag
  nop
  ld ra,0(sp)
  ld a0,8(sp)
  ld a1,16(sp)
  ld a2,24(sp)
  ld a3,32(sp)
  lq s1,48(sp)
  lq s2,64(sp)
  lq s3,80(sp)
  lq s4,96(sp)
  lq s5,112(sp)
  lq s7,128(sp)
  addiu sp,sp,160
ps_go:
  j 0x44EFA0
  nop

; the placed flag (a0): when its spot changed, solve the route to it and redraw the bars
pm_flag:
  addiu sp,sp,-16
  sd ra,0(sp)
{li("s7", ST)}
{li("s5", NODES)}
  lw t0,8(a0)
{ptr_check("t0", "pf_out")}
  lw t1,8(t0)
{li("t2", 0x67616C66)}
  bne t1,t2,pf_out           ; "flag"
  nop
  lw t0,{F_BARN}(s7)
  blez t0,pf_out             ; no bars yet: scale and offsets not known
  nop
  lw s4,{F_N}(s7)
  blez s4,pf_out
  nop
  lw t0,{F_BLOB}(s7)
  beq t0,zero,pf_out
  nop
  lwc1 $f10,{F_S}(s7)
  lwc1 $f12,28(a0)
  lwc1 $f1,{F_OX}(s7)
  sub.s $f12,$f12,$f1
  div.s $f12,$f12,$f10       ; world x
  lwc1 $f13,32(a0)
  lwc1 $f1,{F_OZ}(s7)
  sub.s $f13,$f13,$f1
  div.s $f13,$f13,$f10       ; world z
  lw t0,{F_FOK}(s7)
  beq t0,zero,pf_new
  nop
  lwc1 $f0,{F_FX}(s7)
  c.eq.s $f0,$f12
  bc1f pf_new
  nop
  lwc1 $f0,{F_FZ}(s7)
  c.eq.s $f0,$f13
  bc1t pf_out
  nop
pf_new:
  swc1 $f12,{F_FX}(s7)
  swc1 $f13,{F_FZ}(s7)
  addiu t0,zero,1
  sw t0,{F_FOK}(s7)
  jal pm_solve
  nop
  jal pm_build
  nop
  lw a0,{F_BARN}(s7)
  jal pm_fit
  nop
  jal pm_allbars
  nop
pf_out:
  ld ra,0(sp)
  jr ra
  addiu sp,sp,16

; a0 = bars there are: while the route has more pieces, double the corner tolerance and
; build again (at most FIT_TRIES times), then put the tolerance back. Keeps s-registers.
pm_fit:
  addiu sp,sp,-144
  sd ra,0(sp)
  sw a0,8(sp)
  sq s1,16(sp)
  sq s2,32(sp)
  sq s3,48(sp)
  sq s4,64(sp)
  sq s5,80(sp)
  sq s6,96(sp)
  sq s7,112(sp)
  lui t0,hi(pm_tol)
  lw t1,lo(pm_tol)(t0)
  sw t1,128(sp)
  addiu t1,zero,{FIT_TRIES}
  sw t1,132(sp)
pft_k:
{li("t0", ST)}
  lw t1,{F_PN}(t0)
  lw t2,8(sp)
  slt t3,t2,t1
  beq t3,zero,pft_done
  nop
  lw t1,132(sp)
  beq t1,zero,pft_done
  addiu t1,t1,-1
  sw t1,132(sp)
  lui t0,hi(pm_tol)
  lwc1 $f0,lo(pm_tol)(t0)
  add.s $f0,$f0,$f0
  swc1 $f0,lo(pm_tol)(t0)
  jal pm_build
  nop
  beq zero,zero,pft_k
  nop
pft_done:
  lw t1,128(sp)
  lui t0,hi(pm_tol)
  sw t1,lo(pm_tol)(t0)
  ld ra,0(sp)
  lq s1,16(sp)
  lq s2,32(sp)
  lq s3,48(sp)
  lq s4,64(sp)
  lq s5,80(sp)
  lq s6,96(sp)
  lq s7,112(sp)
  jr ra
  addiu sp,sp,144

; solve the whole route to (f12, f13) at once (s4 = nodes, s5 = NODES, s7 = ST)
pm_solve:
  addiu sp,sp,-32
  sd ra,0(sp)
  sq s0,16(sp)
  swc1 $f12,{F_MX}(s7)
  swc1 $f13,{F_MZ}(s7)
  addiu t1,zero,1
  sw t1,{F_MSET}(s7)
  sw zero,{F_VALID}(s7)
  sw zero,{F_SOLVE}(s7)
  jal nearest_edge
  nop
  bltz v0,pv_out
  nop
  sw v0,{F_SU}(s7)
  sw v1,{F_SV}(s7)
  swc1 $f2,{F_MPX}(s7)
  swc1 $f4,{F_MPY}(s7)
  swc1 $f3,{F_MPZ}(s7)
{lif("$f5", INF)}
  daddu t0,s5,zero
  daddu t1,s4,zero
  ori t2,zero,0xffff
pv_init:
  swc1 $f5,{N_DIST}(t0)
  sh t2,{N_NEXT}(t0)
  addiu t1,t1,-1
  bne t1,zero,pv_init
  addiu t0,t0,48
{node_addr("t0", "v0", "t1")}
  mul.s $f5,$f0,$f1
  swc1 $f5,{N_DIST}(t0)
{node_addr("t0", "v1", "t1")}
{lif("$f5", 1.0)}
  sub.s $f5,$f5,$f0
  mul.s $f5,$f5,$f1
  swc1 $f5,{N_DIST}(t0)
  addiu s0,zero,2000
pv_sweep:
  lw a0,{F_DIR}(s7)
  xori t1,a0,1
  jal sweep
  sw t1,{F_DIR}(s7)
  beq v0,zero,pv_done
  nop
  addiu s0,s0,-1
  bne s0,zero,pv_sweep
  nop
  beq zero,zero,pv_out
  nop
pv_done:
  addiu t1,zero,1
  sw t1,{F_VALID}(s7)
pv_out:
  ld ra,0(sp)
  lq s0,16(sp)
  jr ra
  addiu sp,sp,32

; removeMovieClip, in place of jal 0x457E50 (a1 = the clip; the slot ran addiu a0,a0,36)
pm_remove:
  lui t0,{hi(ST)}
  lw t1,{lo(ST) + F_FLAG}(t0)
  bne a1,t1,pm_rm_go
  nop
  addiu sp,sp,-48
  sd ra,0(sp)
  sd a0,8(sp)
  sd a1,16(sp)
  sq s7,32(sp)
{li("s7", ST)}
  sw zero,{F_FLAG}(s7)
  sw zero,{F_FOK}(s7)
  sw zero,{F_PN}(s7)
  jal pm_allbars
  nop
  ld ra,0(sp)
  ld a0,8(sp)
  ld a1,16(sp)
  lq s7,32(sp)
  addiu sp,sp,48
pm_rm_go:
  j 0x457E50
  nop

; ================= settings (can be changed while the game runs)
pm_w:
  .word {fbits(PM_WIDTH)}
pm_mul:
  .word {fbits(PM_MUL[0])}
  .word {fbits(PM_MUL[1])}
  .word {fbits(PM_MUL[2])}
  .word {fbits(PM_MUL[3])}
pm_add:
  .word {fbits(PM_ADD[0])}
  .word {fbits(PM_ADD[1])}
  .word {fbits(PM_ADD[2])}
  .word {fbits(PM_ADD[3])}
pm_tol:
  .word {fbits(PM_TOL)}
halfw:
  .word {fbits(HALF_WIDTH)}
colour:
  .word {COLOUR}
uvsolid:
  .word {U_SOLID | (V_SOLID << 16)}

; ================= names
{words("name_ps", b"player_settable")}
{words("name_ct", b"city_traffic")}
"""


def build():
    assert DOTS + 16 * NM <= CL and CL + 128 <= VB and VB + 128 <= SCR and SCR + 16 * 128 <= NODES
    assert NODES + 48 * MAXN <= PL and PL + 16 * PLMAX <= SEG and SEG + 32 * SEGMAX <= BARS and BARS + 4 * SEGMAX <= AREA_END
    assert F_IDX + 4 <= 0x100
    code, labels = assemble(CODE, SRC)
    return code, labels


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "live":
    code, labels = build()
    hooks = [(a, o, 0x0C000000 | (labels[l] >> 2)) for a, o, l in HOOKS]
    json.dump({"words": sorted(code.items()), "hooks": hooks, "area": [CODE, ST, AREA_END]},
              open("live.json", "w"))
    print("live.json written,", len(code), "words")


# ---------------------------------------------------------------- test on a dump
def reference(dump):
    """Same route in plain Python (Dijkstra), for comparing with the emulator."""
    import heapq
    w = lambda a: struct.unpack_from("<I", dump, a)[0]
    B = w(w(STREETMAP) + 12)
    n, R = w(B + 20), B + w(B + 16)
    sc = struct.unpack_from("<4f", dump, B + 24)
    s = lambda v, b: (v & ((1 << b) - 1)) - (1 << b) * ((v >> (b - 1)) & 1)
    xs, zs, adj = [], [], []
    for i in range(n):
        w0, w1, w2, w3 = struct.unpack_from("<4I", dump, R + 16 * i)
        xs.append(s(w0 >> 14, 18) * sc[0])
        zs.append(s((((w0 << 30) | ((w1 >> 2) & 0x3fffc000)) & 0xffffffff) >> 14, 18) * sc[2])
        links = [(w1 & 0xff, w2 >> 22), ((w2 >> 14) & 0xff, (w2 >> 4) & 0x3ff),
                 (((w2 & 0xf) << 4) | (w3 >> 28), (w3 >> 18) & 0x3ff), ((w3 >> 10) & 0xff, w3 & 0x3ff)]
        adj.append([b for a, b in links if a != 255 and b < n])
    L = lambda u, v: math.hypot(xs[u] - xs[v], zs[u] - zs[v])

    def near(qx, qz):
        best = None
        for u in range(n):
            for v in adj[u]:
                if v <= u:
                    continue
                dx, dz, l = xs[v] - xs[u], zs[v] - zs[u], L(u, v)
                t = min(1, max(0, ((qx - xs[u]) * dx + (qz - zs[u]) * dz) / (l * l)))
                d2 = (qx - xs[u] - t * dx) ** 2 + (qz - zs[u] - t * dz) ** 2
                if best is None or d2 < best[0]:
                    best = (d2, u, v, t, l)
        return best[1:]
    M = w(MARKER)
    mx, mz = struct.unpack_from("<2f", dump, M + 24)
    su, sv, st, sl = near(mx, mz)
    dist = [math.inf] * n
    nxt = [None] * n
    dist[su], dist[sv] = st * sl, (1 - st) * sl
    pq = [(dist[su], su), (dist[sv], sv)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        for v in adj[u]:
            if d + L(u, v) < dist[v]:
                dist[v], nxt[v] = d + L(u, v), u
                heapq.heappush(pq, (dist[v], v))
    P = w(PLAYER)
    ent = w(w(P + 4)) - 4928
    px, _, pz = struct.unpack_from("<3f", dump, w(ent + 108) + 64)
    a, b, t, l = near(px, pz)
    ca, cb = t * l + dist[a], (1 - t) * l + dist[b]
    f = a if ca <= cb else b
    path = []
    while f is not None:
        path.append(f)
        f = nxt[f]
    return {"marker": (mx, mz), "player": (px, pz), "seed": (su, sv), "D": min(ca, cb),
            "path": path, "xy": [(xs[i], zs[i]) for i in path]}


def test(dump):
    from emu import Emu
    code, labels = build()
    e = Emu(dump)
    for a, v in code.items():
        e.wr(a, 4, v)
    def strcmp(em):
        def cs(a):
            out = b""
            while em.rd(a, 1):
                out += bytes([em.rd(a, 1)])
                a += 1
            return out
        a, b = cs(em.r[4]), cs(em.r[5])
        em.r[2] = 0 if a == b else (1 if a > b else (1 << 64) - 1)
    e.hooks[0x389E00] = strcmp
    H = e.rd(0x5C0748, 4)
    ref = reference(dump)
    for frame in range(40):
        e.steps = 0
        e.call(labels["route_frame"], (H,))
        st = [e.rd(ST + i, 4) for i in range(0, 64, 4)]
        print("frame", frame, "steps", e.steps, "solve", st[5], "valid", st[7], "slots", st[15])
        if st[7] and frame > 2 and st[5] == 0:
            break
    seed = (e.rd(ST + F_SU, 4), e.rd(ST + F_SV, 4))
    print("seed emu", seed, "ref", ref["seed"])
    nd = lambda i: struct.unpack("<f", struct.pack("<I", e.rd(NODES + 48 * i + N_DIST, 4)))[0]
    print("route ref", ref["path"][:12], "... D %.1f" % ref["D"])
    f = ref["path"][0]
    p = [f]
    while True:
        nx = e.rd(NODES + 48 * f + N_NEXT, 2)
        if nx == 0xFFFF or len(p) > 900:
            break
        p.append(nx)
        f = nx
    print("route emu", p[:12], "same" if p == ref["path"] else "DIFFERENT",
          "dist emu %.1f" % nd(ref["path"][0]))
    mgr = e.rd(H + 992, 4)
    dots = []
    for k in range(e.rd(ST + F_NSLOTS, 4)):
        i = e.rd(SLOTS + 4 * k, 4)
        E = mgr + 44 * i
        x, y, z = struct.unpack("<3f", struct.pack("<3I", *(e.rd(E + 68 + 4 * j, 4) for j in range(3))))
        dots.append((i, e.rd(E + 84, 1), round(x, 1), round(y, 1), round(z, 1)))
    print("player", ref["player"], "marker", ref["marker"])
    for d in dots:
        print(" slot", d)
    return e, ref, dots


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "test":
    d = bytearray(open(os.environ.get("GF_DUMP", "now.bin"), "rb").read())
    if len(sys.argv) > 3:                  # test <x> <z>: move the red marker there
        M = struct.unpack_from("<I", d, MARKER)[0]
        struct.pack_into("<2f", d, M + 24, float(sys.argv[2]), float(sys.argv[3]))
    e, ref, dots = test(d)
    e.steps = 0
    e.call(build()[1]["route_frame"], (e.rd(0x5C0748, 4),))
    print("steps a frame once solved", e.steps)


def test_draw(dump, frames=6):
    """Run route_frame, then the game's minimap draw (0x3AF660) with the hooks in,
    capturing the draw calls; writes minimap_test.png."""
    from emu import Emu
    code, labels = build()
    e = Emu(dump)
    for a, v in code.items():
        e.wr(a, 4, v)
    for a, o, l in HOOKS:
        assert e.rd(a, 4) == o, hex(a)
        e.wr(a, 4, 0x0C000000 | (labels[l] >> 2))

    def strcmp(em):
        def cs(a):
            out = b""
            while em.rd(a, 1):
                out += bytes([em.rd(a, 1)])
                a += 1
            return out
        em.r[2] = 0 if cs(em.r[4]) == cs(em.r[5]) else 1
    e.hooks[0x389E00] = strcmp

    def xform(em):             # 0x304008: a0 = M(a2, 4 rows) * (a1.xyz, 1), VU0 in the game
        f = lambda a: struct.unpack("<f", struct.pack("<I", em.rd(a, 4)))[0]
        a0, a1, a2 = (em.r[i] & 0xFFFFFFFF for i in (4, 5, 6))
        v = [f(a1), f(a1 + 4), f(a1 + 8), 1.0]
        for c in range(3):
            em.wr(a0 + 4 * c, 4, struct.unpack("<I", struct.pack("<f", sum(v[r] * f(a2 + 16 * r + 4 * c) for r in range(4))))[0])
    e.hooks[0x304008] = xform

    def sincos(em):            # 0x42C3B8: sinf(f12) to *a0, cosf(f12) to *a1
        a = struct.unpack("<f", struct.pack("<I", em.f[12]))[0]
        em.wr(em.r[4] & 0xFFFFFFFF, 4, struct.unpack("<I", struct.pack("<f", math.sin(a)))[0])
        em.wr(em.r[5] & 0xFFFFFFFF, 4, struct.unpack("<I", struct.pack("<f", math.cos(a)))[0])
    e.hooks[0x42C3B8] = sincos
    IF = 0x60BCC0
    calls = []

    def set_state(em):
        calls.append(("state", em.r[4] & 0xFFFFFFFF, em.r[5] & 0xFFFFFFFF))

    def get_state(em):
        em.wr(em.r[5] & 0xFFFFFFFF, 4, 0)

    def draw(em):
        a = em.r[5] & 0xFFFFFFFF
        vs = []
        for k in range(em.r[6] & 0xFFFF):
            x, y = struct.unpack("<2f", struct.pack("<2I", em.rd(a + 32 * k, 4), em.rd(a + 32 * k + 4, 4)))
            vs.append((x, y, em.rd(a + 32 * k + 16, 2), em.rd(a + 32 * k + 18, 2), em.rd(a + 32 * k + 24, 4)))
        calls.append(("draw", em.r[4] & 0xFF, vs, em.r[23]))
    for off, fn in ((16, set_state), (20, get_state), (32, draw)):
        p = e.rd(IF + off, 4)
        assert p, "draw interface +%d empty" % off
        e.hooks[p] = fn
    H = e.rd(0x5C0748, 4)
    mgr = e.rd(H + 992, 4)
    for _ in range(frames):
        e.call(labels["route_frame"], (H,))
    if os.environ.get("GF_FAKE"):          # put the route points in an L shape around the player
        px, pz = struct.unpack("<2f", struct.pack("<2I", e.rd(mgr + 44 * 126 + 68, 4), e.rd(mgr + 44 * 126 + 76, 4)))
        for k in range(e.rd(ST + F_NSLOTS, 4)):
            i = e.rd(SLOTS + 4 * k, 4)
            x, z = (px - 40 + 3 * k, pz + 5) if k < 14 else (px + 2, pz + 5 - 3 * (k - 13))
            e.wr(mgr + 44 * i + 68, 4, struct.unpack("<I", struct.pack("<f", x))[0])
            e.wr(mgr + 44 * i + 76, 4, struct.unpack("<I", struct.pack("<f", z))[0])
    e.steps = 0
    e.call(0x3AF660, (mgr,))
    print("draw steps", e.steps, "calls", len(calls))
    f = lambda a: struct.unpack("<f", struct.pack("<I", e.rd(a, 4)))[0]
    print("nslots", e.rd(ST + F_NSLOTS, 4), "last", e.rd(ST + F_LAST, 4), "have", e.rd(ST + F_HAVE, 4))
    for k in range(min(8, e.rd(ST + F_NSLOTS, 4))):
        i = e.rd(SLOTS + 4 * k, 4)
        print("  slot", i, "screen %.1f %.1f rim %d seen %d" % (f(SCR + 16 * i), f(SCR + 16 * i + 4), e.rd(SCR + 16 * i + 8, 4), e.rd(SCR + 16 * i + 12, 4)),
              "flags", e.rd(mgr + 44 * i + 84, 1), "pos %.1f %.1f" % (f(mgr + 44 * i + 68), f(mgr + 44 * i + 76)))
    for c in calls:
        if c[0] == "draw":
            v = c[2]
            print("   entry", c[3], "centre %.1f %.1f size %.1f" % ((v[0][0] + v[3][0]) / 2, (v[0][1] + v[3][1]) / 2, abs(v[3][0] - v[0][0])),
                  "world %.1f %.1f" % (f(mgr + 44 * c[3] + 68), f(mgr + 44 * c[3] + 76)) if c[3] < 128 else "")
    lines = [c for c in calls if c[0] == "draw" and c[2][0][2] == U_SOLID]
    icons = [c for c in calls if c[0] == "draw" and c[2][0][2] != U_SOLID]
    print("line colour", hex(lines[0][2][0][4]) if lines else "-")
    print("line pieces", len(lines), "icons", len(icons))
    from PIL import Image, ImageDraw
    im = Image.new("RGB", (640, 480), (40, 40, 40))
    dr = ImageDraw.Draw(im)
    allv = [v for c in calls if c[0] == "draw" for v in c[2]]
    xs = [v[0] for v in allv]
    ys = [v[1] for v in allv]
    print("x range %.1f..%.1f y range %.1f..%.1f" % (min(xs), max(xs), min(ys), max(ys)))
    sx = lambda x: (x - min(xs)) / (max(xs) - min(xs) + 1e-6) * 600 + 20
    sy = lambda y: (y - min(ys)) / (max(ys) - min(ys) + 1e-6) * 440 + 20
    for c in icons:
        v = c[2]
        dr.polygon([(sx(v[i][0]), sy(v[i][1])) for i in (0, 1, 3, 2)], outline=(255, 255, 255))
    for c in lines:
        v = c[2]
        dr.polygon([(sx(v[i][0]), sy(v[i][1])) for i in (0, 1, 3, 2)], fill=(255, 40, 40))
    im.save("minimap_test.png")
    return calls


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "drawtest":
    d = bytearray(open(os.environ.get("GF_DUMP", "now.bin"), "rb").read())
    if len(sys.argv) > 3:
        M = struct.unpack_from("<I", d, MARKER)[0]
        struct.pack_into("<2f", d, M + 24, float(sys.argv[2]), float(sys.argv[3]))
    test_draw(d)


# ---------------------------------------------------------------- pause map test
def test_pm(dump, out="pausemap_test.png", micro=False, flag=None):
    """The pause map as the game runs it: GetHudMarker(0) builds the pieces (pm_idx),
    every GetHudMarker past the real markers hands out a bar (pm_none), attachMovie
    places each bar clip in a fake lvl_mission (pm_attach). With flag = (x, z): a flag
    clip is attached in lvl_flag at that spot, its pulse sets _xscale (pm_set), and
    the bars must now follow the route to the flag. Then removeMovieClip on the flag
    (pm_remove) must hide every bar. Draws roads, bars, player and marker or flag."""
    from PIL import Image, ImageDraw
    e, ref, dots = test(dump)
    code, labels = build()
    f = lambda a: struct.unpack("<f", struct.pack("<I", e.rd(a, 4)))[0]
    sp = 0x01F00000
    e.r[29] = sp
    e.r[2] = 0
    e.call(labels["pm_idx"], ())
    n = e.rd(ST + F_PN, 4)
    print("pieces", n)
    if micro:
        S, OX, OZ, scale = MICRO_S, MICRO_OX, MICRO_OZ, 1.2
    else:
        S, OX, OZ, scale = MACRO_S * MACRO_FLASH, MACRO_OX * MACRO_FLASH, MACRO_OZ * MACRO_FLASH, 0.5
    base = 0x01E00000
    def gstr(a, text):
        e.wr(a, 4, 0x00070001)
        raw = text + b"\0" * (8 - len(text) % 4)
        for i in range(0, len(raw), 4):
            e.wr(a + 8 + i, 4, struct.unpack_from("<I", raw, i)[0])
    gstr(base, b"blip_10")
    gstr(base + 0x40, b"lvl_mission")
    gstr(base + 0x80, b"lvl_flag")
    gstr(base + 0xC0, b"flag")
    gstr(base + 0xE0, b"_xscale")
    gstr(base + 0x400, b"_yscale")
    mission, flagp = base + 0x100, base + 0x140
    e.wr(mission + 8, 4, base + 0x40)
    e.wr(flagp + 8, 4, base + 0x80)
    for a in (0x449688, 0x44EFA0, 0x457E50):
        e.hooks[a] = lambda em: None
    def attach(clip, parent, x, y, depth):
        for i in range(0, 0x60, 4):
            e.wr(clip + i, 4, 0)
        e.wr(clip + 4, 4, CLIP_VT)
        e.wr(clip + 68, 4, parent)
        e.wr(clip + 84, 4, 0x80000000 | (0x4000 + depth))
        for off, v in ((12, scale), (24, scale), (28, x), (32, y), (36, 1.0), (40, 1.0), (44, 1.0), (48, 1.0)):
            e.wr(clip + off, 4, fbits(v))
        e.wr(sp + 32, 4, base)
        e.r[29] = sp
        e.r[16] = clip
        e.r[4] = 0x1234
        e.call(labels["pm_attach"], ())
        assert e.r[4] & 0xffffffff == 0x1234, "pm_attach must hand a0 back"
    # GetHudMarker past the real markers: bars at piece middles, the rest at the player
    clips = []
    real = int(os.environ.get("GF_REAL", "60"))   # the map's real markers come first
    want = min(SEGMAX, IMAX - real)
    for k in range(SEGMAX + 1):
        e.r[29] = sp
        e.wr(ST + F_IDX, 4, real + k)
        got = []
        e.hooks[0x2CDF00] = lambda em: got.append((em.r[4] & 0xffff, struct.unpack("<f", struct.pack("<I", em.f[12]))[0], struct.unpack("<f", struct.pack("<I", em.f[13]))[0]))
        e.hooks[0x582FE0] = lambda em: got.append(None)
        e.call(labels["pm_none"], ())
        if got[0] is None:
            assert k == want and real + k <= IMAX, "bars handed out: %d" % k
            break
        t, x, z = got[0]
        assert t == TYPE_ROUTE
        clip = base + 0x1000 + 0x80 * k
        attach(clip, mission, x * S + OX, z * S + OZ, 20 + k)
        clips.append(clip)
    def matrices():
        return [[f(c + 4 * j) for j in range(3, 17)] for c in clips]
    def segs():
        return [[f(SEG + 32 * k + 4 * j) for j in range(5)] for k in range(e.rd(ST + F_PN, 4))]
    bars = matrices()
    shown = sum(1 for m in bars if any(m[:4]))
    print("bars", len(clips), "shown", shown)
    assert shown == n
    m = bars[0]
    print(" bar 0 matrix", [round(v, 3) for v in m[:6]], "mult", m[6:10], "add", [round(v, 3) for v in m[10:14]])
    goal = ref["marker"]
    if flag:
        fclip = base + 0x3000
        fx, fz = flag
        attach(fclip, flagp, fx * S + OX, fz * S + OZ, 0)
        e.wr(fclip + 8, 4, base + 0xC0)
        assert e.rd(ST + F_FLAG, 4) == fclip
        assert not any(any(m[:4]) for m in matrices()), "a new flag hides the old route"
        # a set of another property, then of another clip's _xscale: nothing happens
        e.wr(sp - 64, 4, base + 0x400)
        e.r[4], e.r[5] = fclip, sp - 64
        e.call(labels["pm_set"], ())
        e.wr(sp - 64, 4, base + 0xE0)
        e.r[4], e.r[5] = clips[0], sp - 64
        e.call(labels["pm_set"], ())
        assert e.rd(ST + F_PN, 4) == 0
        # the pulse
        e.r[4], e.r[5], e.r[6], e.r[7] = fclip, sp - 64, 0x77, 0x99
        st0 = e.steps
        e.call(labels["pm_set"], ())
        print(" route solved in", e.steps - st0, "instructions")
        assert (e.r[4], e.r[5], e.r[6] & 0xffffffff, e.r[7]) == (fclip, sp - 64, 0x77, 0x99), "pm_set must keep a0-a3"
        n2 = e.rd(ST + F_PN, 4)
        bars = matrices()
        shown = sum(1 for m in bars if any(m[:4]))
        print("flag", flag, "pieces", n2, "shown", shown)
        assert n2 > 0 and shown == min(n2, len(clips)), (n2, shown)
        assert n2 <= len(clips) or e.rd(ST + F_PN, 4) == n2, "the route was fitted to the bars"
        sg = segs()
        last = sg[-1]
        end = (last[0] + last[2] * last[4] / 2, last[1] + last[3] * last[4] / 2)
        print(" route ends at", [round(v, 1) for v in end])
        goal = flag
        # a second pulse at the same spot does not solve again
        e.wr(ST + F_PN, 4, 12345)
        e.r[4], e.r[5] = fclip, sp - 64
        e.call(labels["pm_set"], ())
        assert e.rd(ST + F_PN, 4) == 12345
        e.wr(ST + F_PN, 4, n2)
        # remove the flag: the bars go
        e.r[4], e.r[5] = 0x5555, fclip
        e.call(labels["pm_remove"], ())
        assert e.r[5] == fclip and e.r[4] == 0x5555
        assert not any(any(m[:4]) for m in matrices()), "removing the flag hides the route"
        assert e.rd(ST + F_FLAG, 4) == 0
        print(" flag removed: bars hidden")
        e.wr(ST + F_PN, 4, n2)
        for k, c in enumerate(clips):
            e.r[4], e.r[5] = c, k
            e.call(labels["pm_bar"], ())
        bars = matrices()
        sg = segs()
    else:
        sg = segs()
    # picture: roads grey, bars purple, in map units around the route
    w = lambda a: struct.unpack_from("<I", dump, a)[0]
    pts = [(mx * S + OX, mz * S + OZ) for mx, mz, *_ in sg] or [(0, 0)]
    x0 = min(p[0] for p in pts) - 40
    y0 = min(p[1] for p in pts) - 40
    x1 = max(p[0] for p in pts) + 40
    y1 = max(p[1] for p in pts) + 40
    k = 800 / max(x1 - x0, y1 - y0)
    im = Image.new("RGB", (int((x1 - x0) * k) + 1, int((y1 - y0) * k) + 1), (40, 48, 40))
    dr = ImageDraw.Draw(im)
    P = lambda x, y: ((x - x0) * k, (y - y0) * k)
    B = w(w(STREETMAP) + 12)
    nn = w(B + 20)
    nodes = [(f(NODES + 48 * i), f(NODES + 48 * i + 8)) for i in range(nn)]
    for i in range(nn):
        for j in range(4):
            nb = e.rd(NODES + 48 * i + N_NB + 2 * j, 2)
            if nb != 0xFFFF and nb > i:
                a, b = nodes[i], nodes[nb]
                dr.line([P(a[0] * S + OX, a[1] * S + OZ), P(b[0] * S + OX, b[1] * S + OZ)], fill=(110, 120, 110), width=1)
    for m in bars:
        a, b, c, d, tx, ty = m[:6]
        if not any((a, b, c, d)):
            continue
        corners = [(-5, -6), (5, -6), (5, 6), (-5, 6)]
        poly = [P(a * x + c * y + tx, b * x + d * y + ty) for x, y in corners]
        dr.polygon(poly, fill=(180, 40, 254))
    px, pz = ref["player"]
    for (x, z), col in (((px, pz), (255, 255, 255)), (goal, (255, 40, 40))):
        cx, cy = P(x * S + OX, z * S + OZ)
        dr.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], outline=col, width=2)
    im.save(out)
    print("wrote", out)
    return sg, bars


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "pmtest":
    d = bytearray(open(os.environ.get("GF_DUMP", "now.bin"), "rb").read())
    if len(sys.argv) > 3:
        M = struct.unpack_from("<I", d, MARKER)[0]
        struct.pack_into("<2f", d, M + 24, float(sys.argv[2]), float(sys.argv[3]))
    fl = os.environ.get("GF_FLAG")
    test_pm(d, micro=os.environ.get("GF_MICRO") == "1",
            flag=tuple(float(v) for v in fl.split(",")) if fl else None)
