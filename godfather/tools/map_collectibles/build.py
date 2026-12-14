"""Pause map collectibles for The Godfather (PS2, SLUS-21385 / D850707E).

The pause map (maps.swf) asks the game for its "special buildings":
  GetNumOfBuildings()          native 0x2CE688  -> count of the building list
  GetVenueInfo(i)              native 0x2CE8F0  -> venue data or undefined
  GetSpecialBuildingInfo(i)    native 0x2CE6C0  -> {type, posX, posZ} or undefined
The building list is *0x5C074C: +192 array of 24-byte records (record = array
+ 24*i + 4: key, x, z, flags), +196 count (220).

This patch appends one entry per film reel not yet picked up and per safe not
yet cracked:
  CNT  (hook 0x2CE69C) builds the list at RT and returns count + K.
  VEN  (hook 0x2CE94C) returns undefined for the added indexes.
  SPC  (hook 0x2CE700) returns {type, x, z} for the added indexes through the
       game's own builder 0x2CDF00.
  MM   (hook 0x15FE34, a call made every frame by the HUD minimap update)
       puts a pink X (safe) or brown X (film reel) on the HUD minimap for the
       nearest MM_K of them within MM_R units of the player, with the minimap's
       own markers (two copies of the red marker's def, recoloured, hidden past
       the minimap's edge).
A reel counts as picked up when its 16-byte entity id is in the list at
*0x59973C (+16 array of 24-byte entries, +20 count). A safe counts as cracked
when flags bit 0x10000000 is set in its building record.

Usage:
  GF_DUMP=<dump> python build.py        check against the dump, write
                                        ../../MapCollectibles/SLUS-21385_D850707E.pnach
  GF_DUMP=<dump> python build.py live   write live.json for live_write.py
The dump (a 32 MB memory dump from a save state) is only used to look up each
safe's index in the game's building list and to check the hooks and the cave.
"""
import json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from asm import assemble, hi, lo

COLL = json.load(open(os.path.join(HERE, "..", "collectibles.json")))

DATA = 0x0F0000          # type words, symbol names, safe table, reel table (in the .pnach)
NAMES = DATA + 0x08      # "blip_13\0" "blip_14\0"
SAFES = DATA + 0x20      # 100 x [building index, key, x, z]
REELS = DATA + 0x700     # 100 x [16-byte id, x, z]
CODE = 0x0F2000
RT = 0x0F8000            # runtime only: K, movie, saved fields, then K x [type, x, z]
LIST = RT + 0x20
RT2 = 0x0FA000           # runtime only: the extended symbol table and the two new X symbols
NEWCT = RT2              # 179 character pointers
NEWEX = RT2 + 0x300      # 44 exports
SYM = RT2 + 0x500        # + 0x400 per colour: sprite, frame, items, PlaceObject, shape, handle, geometry
LEG = DATA + 0x1800      # legend rows "Films" and "Safes": game strings, numbers, push lists, a jump-out block
LEG_CODE = LEG + 0xD0

# The legend (Square, "Show/Hide Menu") is the array pointsOfInterestMenu that the
# map script builds from 25 {name, blip} objects. In the loaded script, 0x7601 is
# the push for "$pause_map_menu_set_blip" (Destination Target) and 0x7649 the
# push of the count 25 (offsets from the "Apt Data" header = movie - 0x648).
OFS_DEST = 0x7601
OFS_COUNT = 0x7649
COUNT_LIST = 0xC908      # the count push's own list (offset from the "Apt Data" header)
STR_VT = 0x5BA2B0        # vtable of a game string object
# A game value's first word holds a 12-bit reference count at bits 6-17 and a "never
# free" flag at bit 24 (set by the game itself when the count overflows). The added
# strings and numbers get count 4095 + that flag, so the game never frees them. The
# string text's own u16 count gets 0x8000. These words are written by legend() each
# time the map loads, never by the .pnach (the game may change them).
STR_HDR = 0x0303FFF1     # string (0x02 << 24) + never free + count 4095
INT_HDR = 0x0F03FFF1     # number (0x0E << 24) + never free + count 4095
TEXT_REFS = 0x8000
INT_VT = 0x5BAE90        # vtable of a game number value

TYPE_SAFE = 13           # pink X
TYPE_REEL = 14           # brown X
OLD_RED = 0xFF2323A5     # the X's red fill (RGBA a5 23 23 ff)
COLOURS = [0xFFB469FF, 0xFF235596]   # pink ff 69 b4, brown 96 55 23

BLD_LIST = 0x5C074C
REEL_REG = 0x59973C

# HUD minimap (see pcsx2_patching.txt, Route to Marker: HUD MINIMAP MARKERS). HudMap H is a0
# of 0x162B98, called every frame at 0x15FE34; mgr = *(H+992); 128 entries of 44 bytes at
# mgr+44: +24 x, y, z, +36 def, +40 flags (bit 0 used, bit 1 shown). Def: +0 name, +8
# texture handle, +32 size, +40 mask (0x4 = hide past the edge, 0x400 = slots from the top),
# +44 colour R, G, B, A bytes with 0x80 = full.
MM = 0x0FC000            # runtime only
M_MGR, M_NS, M_N, M_REAL, M_PX, M_PY, M_PZ = 0, 4, 8, 12, 16, 20, 24
MM_SLOTS = MM + 0x40     # minimap entry indexes we own
MM_BEST = MM + 0x100     # nearest ones this frame: distance squared, x, z, def
MM_DEF_S = MM + 0x200    # 60-byte def copies
MM_DEF_R = MM + 0x240
MM_POS = MM + 0x280      # 16 zero bytes, the position handed to AddMarker
MM_END = MM + 0x300
MM_K = 16                # most X's on the minimap at once
MM_R = 150.0             # only those this close (the minimap shows about 29 units on foot)
MM_SIZE = 18.0           # the red marker is 24
MM_COLOUR_S = 0xFF5A3480 # pink ff 69 b4 at 0x80 = full
MM_COLOUR_R = 0xFF112A4B # brown 96 55 23
H_ADD_MARKER = 0x163EE8  # (H, def, position, floor, 0, 0) -> index or -1
H_FIND_DEF = 0x3B0058    # (mgr, name) -> def or 0
PLAYER_OK = 0x5C0734
PLAYER = 0x5C0754

HOOKS = [  # (address, original word, new word label)
    (0x2CE69C, 0x0C11ADA0, "cnt"),   # jal 0x46B680 in GetNumOfBuildings
    (0x2CE94C, 0x0C048A4A, "ven"),   # jal 0x122928 in GetVenueInfo
    (0x2CE700, 0x0C048A4A, "spc"),   # jal 0x122928 in GetSpecialBuildingInfo
    (0x45CF30, 0x0C111FDC, "unl"),   # jal 0x447F70, the movie unload, when a movie closes
    (0x15FE34, 0x0C058AE6, "mm"),    # jal 0x162B98 in the HUD minimap update, every frame
]

SRC = f"""
cnt:                         ; v0 = building list, a0 = its count N
  addiu sp,sp,-32
  sd ra,0(sp)
  sw a0,8(sp)
  sw v0,12(sp)
  jal patch
  nop
  ld ra,0(sp)
  lw a0,8(sp)
  lw v0,12(sp)
  addiu sp,sp,32
  lui t0,{hi(RT)}
  addiu t0,t0,{lo(RT)}
  addiu t1,t0,{LIST-RT}
  daddu t9,zero,zero
  lui t8,{hi(DATA)}
  addiu t8,t8,{lo(DATA)}
  lw t2,192(v0)
  lui t3,{hi(SAFES)}
  addiu t3,t3,{lo(SAFES)}
  addiu t4,zero,{len(COLL['safes'])}
  lw t7,4(t8)
safe_loop:
  beq t4,zero,safes_done
  nop
  lw t5,0(t3)
  sltu t6,t5,a0
  beq t6,zero,safe_next
  addiu t6,zero,24
  mult t6,t5,t6
  addu t6,t2,t6
  lw t5,4(t6)
  lw v1,4(t3)
  bne t5,v1,safe_next
  nop
  lw t5,16(t6)
  lui v1,0x1000
  and t5,t5,v1
  bne t5,zero,safe_next
  nop
  sw t7,0(t1)
  lw t5,8(t3)
  sw t5,4(t1)
  lw t5,12(t3)
  sw t5,8(t1)
  addiu t1,t1,12
  addiu t9,t9,1
safe_next:
  addiu t3,t3,16
  beq zero,zero,safe_loop
  addiu t4,t4,-1
safes_done:
  lui t2,{hi(REEL_REG)}
  lw t2,{lo(REEL_REG)}(t2)
  beq t2,zero,reels_done
  nop
  lw t3,16(t2)
  lw t4,20(t2)
  lw t7,0(t8)
  lui t5,{hi(REELS)}
  addiu t5,t5,{lo(REELS)}
  addiu t6,zero,{len(COLL['film_reels'])}
reel_loop:
  beq t6,zero,reels_done
  nop
  daddu v0,t3,zero
  daddu v1,t4,zero
srch:
  beq v1,zero,notfound
  nop
  lw a1,0(v0)
  lw a2,0(t5)
  bne a1,a2,snext
  nop
  lw a1,4(v0)
  lw a2,4(t5)
  bne a1,a2,snext
  nop
  lw a1,8(v0)
  lw a2,8(t5)
  bne a1,a2,snext
  nop
  lw a1,12(v0)
  lw a2,12(t5)
  bne a1,a2,snext
  nop
  beq zero,zero,reel_next
  nop
snext:
  addiu v0,v0,24
  beq zero,zero,srch
  addiu v1,v1,-1
notfound:
  sw t7,0(t1)
  lw a1,16(t5)
  sw a1,4(t1)
  lw a1,20(t5)
  sw a1,8(t1)
  addiu t1,t1,12
  addiu t9,t9,1
reel_next:
  addiu t5,t5,24
  beq zero,zero,reel_loop
  addiu t6,t6,-1
reels_done:
  sw t9,0(t0)
  addu a0,a0,t9
  j 0x46B680
  nop

ven:                         ; a0 = building list, a1 = index
  lw t0,196(a0)
  sltu t0,a1,t0
  beq t0,zero,ven_out
  nop
  j 0x122928
  nop
ven_out:
  j 0x2CEB94                 ; GetVenueInfo's "return undefined"
  nop

spc:                         ; a0 = building list, a1 = index
  lw t0,196(a0)
  sltu t1,a1,t0
  beq t1,zero,spc_mine
  nop
  j 0x122928
  nop
spc_mine:
  subu t1,a1,t0
  lui t2,{hi(RT)}
  addiu t2,t2,{lo(RT)}
  lw t3,0(t2)
  sltu t4,t1,t3
  beq t4,zero,spc_none
  addiu t4,zero,12
  mult t4,t1,t4
  addu t4,t2,t4
  lw a0,{LIST-RT}(t4)
  lwc1 $f12,{LIST-RT+4}(t4)
  lwc1 $f13,{LIST-RT+8}(t4)
  lui ra,{hi(0x2CE78C)}
  addiu ra,ra,{lo(0x2CE78C)}
  j 0x2CDF00                 ; build {{type, posX, posZ}}, return through 0x2CE78C
  nop
spc_none:
  j 0x2CE770                 ; GetSpecialBuildingInfo's "return undefined"
  nop

; ---- add "blip_13" (pink X) and "blip_14" (brown X) to the loaded map movie
patch:
  addiu sp,sp,-96
  sd ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  sq s3,64(sp)
  lui t0,{hi(RT)}
  addiu t0,t0,{lo(RT)}
  lw s0,4(t0)                ; movie found last time
  beq s0,zero,scan
  nop
  daddu a0,s0,zero
  jal is_movie
  nop
  bne v0,zero,check
  nop
scan:                        ; from the end of the game's own program (0x646ED0) to the end of memory:
  lui s0,0x0065              ; the movie has been seen at 0x1678958 and at 0xE2AD18
  lui s1,0x0200
scan_loop:
  daddu a0,s0,zero
  jal is_movie
  nop
  bne v0,zero,found
  nop
  addiu s0,s0,4
  bne s0,s1,scan_loop
  nop
  beq zero,zero,patch_done
  nop
found:
  lui t0,{hi(RT)}
  addiu t0,t0,{lo(RT)}
  sw s0,4(t0)
check:
  jal legend
  nop
  lw t1,48(s0)               ; export count: 42 = not yet extended
  addiu t2,zero,42
  bne t1,t2,patch_done
  nop
  lui t0,{hi(RT)}
  addiu t0,t0,{lo(RT)}
  lw s1,24(s0)               ; old character table
  sw s1,8(t0)                ; saved for the unload hook
  lw t1,52(s0)
  sw t1,12(t0)
  lui a0,{hi(NEWCT)}
  addiu a0,a0,{lo(NEWCT)}
  daddu a1,s1,zero
  jal copyw
  addiu a2,zero,700          ; 175 pointers
  lui a0,{hi(NEWEX)}
  addiu a0,a0,{lo(NEWEX)}
  lw a1,52(s0)
  jal copyw
  addiu a2,zero,336          ; 42 exports
  daddu s3,zero,zero         ; colour 0 = pink, 1 = brown
colour_loop:
  sll s2,s3,10
  lui t0,{hi(SYM)}
  addiu t0,t0,{lo(SYM)}
  addu s2,s2,t0              ; s2 = this colour's area
  ; sprite = copy of char 50 (blip_10), its own frame, item list and PlaceObject
  daddu a0,s2,zero
  lw a1,200(s1)
  jal copyw
  addiu a2,zero,20
  addiu t0,s2,0x20
  sw t0,12(s2)
  addiu a0,s2,0x20
  lw t1,200(s1)
  lw a1,12(t1)
  jal copyw
  addiu a2,zero,8
  addiu t0,s2,0x28
  sw t0,0x24(s2)
  addiu t0,s2,0x30
  sw t0,0x28(s2)
  addiu a0,s2,0x30
  lw t1,200(s1)
  lw t1,12(t1)
  lw t1,4(t1)
  lw a1,0(t1)
  jal copyw
  addiu a2,zero,64
  addiu t0,s3,177
  sw t0,0x3C(s2)             ; PlaceObject character = new shape
  ; shape = copy of char 49 with its own geometry handle and geometry
  addiu a0,s2,0x80
  lw a1,196(s1)
  jal copyw
  addiu a2,zero,28
  addiu t0,s2,0xA0
  sw t0,0x98(s2)
  addiu a0,s2,0xA0
  lw t1,196(s1)
  lw a1,24(t1)
  jal copyw
  addiu a2,zero,72
  addiu t0,s2,0x100
  sw t0,0xA4(s2)
  addiu a0,s2,0x100
  lw t1,196(s1)
  lw t1,24(t1)
  lw a1,4(t1)
  jal copyw
  addiu a2,zero,588
  lw t1,0x200(s2)            ; red fill colour of the copy
  lui t2,{hi(OLD_RED)}
  addiu t2,t2,{lo(OLD_RED)}
  bne t1,t2,no_colour
  nop
  lui t0,{hi(DATA)}
  addiu t0,t0,{lo(DATA)}
  sll t1,s3,2
  addu t0,t0,t1
  lw t1,0x18(t0)             ; colour word for this colour
  sw t1,0x200(s2)
no_colour:
  lui t0,{hi(NEWCT)}
  addiu t0,t0,{lo(NEWCT)}
  sll t1,s3,2
  addu t0,t0,t1
  sw s2,700(t0)              ; character 175 + colour = sprite
  addiu t1,s2,0x80
  sw t1,708(t0)              ; character 177 + colour = shape
  lui t0,{hi(NEWEX)}
  addiu t0,t0,{lo(NEWEX)}
  sll t1,s3,3
  addu t0,t0,t1
  lui t1,{hi(NAMES)}
  addiu t1,t1,{lo(NAMES)}
  sll t2,s3,3
  addu t1,t1,t2
  sw t1,336(t0)
  addiu t1,s3,175
  sw t1,340(t0)
  addiu s3,s3,1
  addiu t0,zero,2
  bne s3,t0,colour_loop
  nop
  addiu t0,zero,179
  sw t0,20(s0)
  lui t0,{hi(NEWCT)}
  addiu t0,t0,{lo(NEWCT)}
  sw t0,24(s0)
  addiu t0,zero,44
  sw t0,48(s0)
  lui t0,{hi(NEWEX)}
  addiu t0,t0,{lo(NEWEX)}
  sw t0,52(s0)
patch_done:
  ld ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  lq s3,64(sp)
  jr ra
  addiu sp,sp,96

; ---- legend: jump out of the push for Destination Target to push Safes and Films
; first, and raise the array count from 25 to 27 (s0 = movie)
legend:
  lui t2,{hi(LEG)}
  addiu t2,t2,{lo(LEG)}
  lui t3,{hi(STR_HDR)}
  addiu t3,t3,{lo(STR_HDR)}
  sw t3,0x00(t2)
  sw t3,0x10(t2)
  lui t3,{hi(INT_HDR)}
  addiu t3,t3,{lo(INT_HDR)}
  sw t3,0x20(t2)
  sw t3,0x2C(t2)
  sw t3,0x38(t2)
  lui t3,5                   ; text length 5 ("Films", "Safes") and count 0x8000
  ori t3,t3,{TEXT_REFS}
  sw t3,0x50(t2)
  sw t3,0x60(t2)
  addiu t0,s0,{OFS_DEST-0x648}
  lbu t1,0(t0)
  addiu t2,zero,0x96
  bne t1,t2,leg_out          ; already jumps out, or not the expected script
  nop
  lw t1,{OFS_DEST+3-0x648}(s0)
  addiu t2,zero,5
  bne t1,t2,leg_out
  nop
  lbu t1,{OFS_COUNT-0x648}(s0)
  addiu t2,zero,0x96
  bne t1,t2,leg_out
  nop
  lw t1,{OFS_COUNT+3-0x648}(s0)
  addiu t2,zero,1
  bne t1,t2,leg_out
  nop
  lw t1,{OFS_DEST+7-0x648}(s0)   ; the original push list
  lui t2,{hi(LEG)}
  addiu t2,t2,{lo(LEG)}
  lw t3,0(t1)                ; "name"
  sw t3,0x80(t2)
  sw t3,0xA0(t2)
  lw t3,8(t1)                ; "blip"
  sw t3,0x88(t2)
  sw t3,0xA8(t2)
  lw t3,16(t1)               ; 2
  sw t3,0x90(t2)
  sw t3,0xB0(t2)
  sw t1,{LEG_CODE-LEG+0x20}(t2)
  addiu t3,s0,{OFS_DEST+11-0x648}   ; back to the InitObject after the push
  addiu t4,t2,{LEG_CODE-LEG+0x2C}
  subu t3,t3,t4
  sw t3,{LEG_CODE-LEG+0x28}(t2)
  addiu t3,t2,0xC0
  sw t3,{OFS_COUNT+7-0x648}(s0)  ; count 27
  addiu t3,t2,{LEG_CODE-LEG}
  addiu t4,s0,{OFS_DEST+7-0x648}
  subu t3,t3,t4
  sw t3,{OFS_DEST+3-0x648}(s0)   ; jump offset
  addiu t3,zero,0x99
  sb t3,{OFS_DEST-0x648}(s0)     ; push -> jump
leg_out:
  jr ra
  nop

is_movie:                    ; a0 = address; v0 = 1 if the loaded pause map movie is there
  daddu v0,zero,zero
  lw t1,0(a0)
  addiu t2,zero,9
  bne t1,t2,im_out
  nop
  lw t1,4(a0)
  bne t1,a0,im_out
  nop
  lw t1,28(a0)
  addiu t2,zero,0x200
  bne t1,t2,im_out
  nop
  lw t1,20(a0)
  addiu t2,zero,175
  beq t1,t2,im_yes
  addiu t2,zero,179
  bne t1,t2,im_out
  nop
im_yes:
  addiu v0,zero,1
im_out:
  jr ra
  nop

copyw:                       ; a0 = to, a1 = from, a2 = bytes (multiple of 4, not 0)
  lw t9,0(a1)
  sw t9,0(a0)
  addiu a0,a0,4
  addiu a1,a1,4
  addiu a2,a2,-4
  bne a2,zero,copyw
  nop
  jr ra
  nop

; ---- before the game unloads a movie, put the map movie's own tables and legend pushes back
unl:                         ; a0 = movie + 8
  lui t0,{hi(RT)}
  addiu t0,t0,{lo(RT)}
  lw t1,4(t0)
  addiu t2,a0,-8
  bne t1,t2,unl_go
  nop
  lw t3,48(t2)
  addiu t4,zero,44
  bne t3,t4,unl_script
  nop
  addiu t3,zero,175
  sw t3,20(t2)
  lw t3,8(t0)
  sw t3,24(t2)
  addiu t3,zero,42
  sw t3,48(t2)
  lw t3,12(t0)
  sw t3,52(t2)
unl_script:                  ; the game frees every value the script's push lists hold,
  lbu t3,{OFS_DEST-0x648}(t2)    ; so put the legend pushes back to the movie's own
  addiu t4,zero,0x99
  bne t3,t4,unl_clear
  nop
  addiu t3,zero,5
  sw t3,{OFS_DEST+3-0x648}(t2)
  addiu t3,zero,0x96
  sb t3,{OFS_DEST-0x648}(t2)
  ori t3,zero,{COUNT_LIST-0x648}    ; above 0x7FFF: ori, not addiu
  addu t3,t2,t3
  sw t3,{OFS_COUNT+7-0x648}(t2)
unl_clear:
  sw zero,4(t0)
unl_go:
  j 0x447F70
  nop
"""

def _fb(v):
    return struct.unpack("<I", struct.pack("<f", v))[0]


def li(reg, v):
    v &= 0xFFFFFFFF
    if v < 0x10000:
        return "  ori %s,zero,0x%x\n" % (reg, v)
    s = "  lui %s,0x%x\n" % (reg, v >> 16)
    if v & 0xFFFF:
        s += "  ori %s,%s,0x%x\n" % (reg, reg, v & 0xFFFF)
    return s


def lif(freg, v, tmp="at"):
    return li(tmp, _fb(v)) + "  mtc1 %s,%s\n" % (tmp, freg)


def ptr(reg, fail):
    """Go to fail unless 0x100000 <= reg < 0x2000000 and reg is word aligned."""
    return ("  lui t9,0x10\n  sltu t8,%s,t9\n  bne t8,zero,%s\n  nop\n"
            "  lui t9,0x200\n  sltu t8,%s,t9\n  beq t8,zero,%s\n  nop\n"
            "  andi t8,%s,3\n  bne t8,zero,%s\n  nop\n" % (reg, fail, reg, fail, reg, fail))


def la(reg, label):
    return "  lui %s,hi(%s)\n  addiu %s,%s,lo(%s)\n" % (reg, label, reg, reg, label)


fb = _fb
MM_DEF_S_L, MM_POS_L = MM_DEF_S, MM_POS
SRC += f"""
; ================= HUD minimap: an X for each safe and film reel near the player
mm:                          ; in place of jal 0x162B98 (a0 = HudMap)
  addiu sp,sp,-160
  sd ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  sq s3,64(sp)
  sq s4,80(sp)
  sq s5,96(sp)
  sq s6,112(sp)
  sq s7,128(sp)
  jal 0x162B98
  daddu s0,a0,zero
  lui s1,{hi(MM)}
  addiu s1,s1,{lo(MM)}
  lw s2,992(s0)
{ptr("s2", "mm_out")}
  lw t0,{M_MGR}(s1)
  beq t0,s2,mm_have
  nop
  sw zero,{M_NS}(s1)           ; a new minimap: its entries are not ours
  sw zero,{M_REAL}(s1)
  sw s2,{M_MGR}(s1)
mm_have:
  lw t0,{M_REAL}(s1)
  bne t0,zero,mm_defs
  nop
  daddu a0,s2,zero
{la("a1", "mm_name_ps")}
  jal {H_FIND_DEF}
  nop
  beq v0,zero,mm_out
  nop
  sw v0,{M_REAL}(s1)
  jal mm_make_defs
  daddu a0,v0,zero
mm_defs:
  lw t0,{M_REAL}(s1)           ; the red marker's picture each frame (it can be reloaded)
  lw t1,4(t0)
  lw t2,8(t0)
  lui t3,{hi(MM_DEF_S)}
  addiu t3,t3,{lo(MM_DEF_S)}
  sw t1,4(t3)
  sw t2,8(t3)
  sw t1,0x44(t3)
  sw t2,0x48(t3)
  jal mm_check
  nop
  sw zero,{M_N}(s1)
  jal mm_player
  nop
  beq v0,zero,mm_show
  nop
  jal mm_pick
  nop
  ; one more entry for each X past the ones we have
mm_alloc:
  lw t0,{M_NS}(s1)
  lw t1,{M_N}(s1)
  slt t2,t0,t1
  beq t2,zero,mm_show
  nop
  daddu a0,s0,zero
{li("a1", MM_DEF_S)}
{li("a2", MM_POS)}
  daddu a3,zero,zero
  daddu t0,zero,zero
  jal {H_ADD_MARKER}
  daddu t1,zero,zero
  bltz v0,mm_full
  nop
  lw t0,{M_NS}(s1)
  sll t1,t0,2
  addu t1,t1,s1
  sw v0,{MM_SLOTS-MM}(t1)
  addiu t0,t0,1
  beq zero,zero,mm_alloc
  sw t0,{M_NS}(s1)
mm_full:
  lw t0,{M_NS}(s1)             ; no free entry: show only as many as we have
  sw t0,{M_N}(s1)
mm_show:
  lw s3,{M_NS}(s1)
  beq s3,zero,mm_out
  nop
  daddu s4,zero,zero
  lui s5,{hi(MM_BEST)}
  addiu s5,s5,{lo(MM_BEST)}
  lw s6,{M_N}(s1)
mm_sh:
  sll t0,s4,2
  addu t0,t0,s1
  lw t0,{MM_SLOTS-MM}(t0)
  addiu t1,zero,44
  mult t0,t0,t1
  addu t0,t0,s2
  lbu t1,84(t0)
  slt t2,s4,s6
  beq t2,zero,mm_hide
  andi t1,t1,0xfd
  lw t2,12(s5)
  sw t2,80(t0)                 ; def: pink or brown
  lw t2,4(s5)
  sw t2,68(t0)
  lw t2,{M_PY}(s1)
  sw t2,72(t0)
  lw t2,8(s5)
  sw t2,76(t0)
  ori t1,t1,2
mm_hide:
  sb t1,84(t0)
  addiu s4,s4,1
  bne s4,s3,mm_sh
  addiu s5,s5,16
mm_out:
  ld ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  lq s3,64(sp)
  lq s4,80(sp)
  lq s5,96(sp)
  lq s6,112(sp)
  lq s7,128(sp)
  jr ra
  addiu sp,sp,160

; two copies of the red marker's def (a0): own name, size, colour, hidden past the edge
mm_make_defs:
  lui t0,{hi(MM_DEF_S)}
  addiu t0,t0,{lo(MM_DEF_S)}
  addiu t3,zero,2
mmd_one:
  daddu t1,a0,zero
  daddu t4,t0,zero
  addiu t2,zero,60
mmd_cp:
  lw t5,0(t1)
  sw t5,0(t4)
  addiu t1,t1,4
  addiu t4,t4,4
  addiu t2,t2,-4
  bne t2,zero,mmd_cp
  nop
  lui t5,{fb(MM_SIZE) >> 16}
  sw t5,32(t0)
  lw t5,40(t0)
  ori t5,t5,4
  sw t5,40(t0)
  addiu t3,t3,-1
  bne t3,zero,mmd_one
  addiu t0,t0,0x40
  lui t0,{hi(MM_DEF_S)}
  addiu t0,t0,{lo(MM_DEF_S)}
{la("t1", "mm_name_s")}
  sw t1,0(t0)
{la("t1", "mm_name_r")}
  sw t1,0x40(t0)
{li("t1", MM_COLOUR_S)}
  sw t1,44(t0)
{li("t1", MM_COLOUR_R)}
  jr ra
  sw t1,0x6C(t0)

; our entries still ours? if not, forget them all (the game cleared or reused them)
mm_check:
  lw t0,{M_NS}(s1)
  beq t0,zero,mmc_out
  daddu t1,s1,zero
mmc_l:
  lw t2,{MM_SLOTS-MM}(t1)
  sltiu t3,t2,128
  beq t3,zero,mmc_lost
  addiu t3,zero,44
  mult t2,t2,t3
  addu t2,t2,s2
  lbu t3,84(t2)
  andi t3,t3,1
  beq t3,zero,mmc_lost
  nop
  lw t3,80(t2)
{li("t4", MM_DEF_S)}
  beq t3,t4,mmc_ok
  nop
{li("t4", MM_DEF_R)}
  bne t3,t4,mmc_lost
  nop
mmc_ok:
  addiu t0,t0,-1
  bne t0,zero,mmc_l
  addiu t1,t1,4
mmc_out:
  jr ra
  nop
mmc_lost:
  jr ra
  sw zero,{M_NS}(s1)

; player position into M_PX, M_PY, M_PZ: v0 = 1, or 0 when there is no player
mm_player:
  daddu v0,zero,zero
  lui t0,{hi(PLAYER_OK)}
  lw t0,{lo(PLAYER_OK)}(t0)
  beq t0,zero,mmp_out
  nop
  lui t0,{hi(PLAYER)}
  lw t0,{lo(PLAYER)}(t0)
{ptr("t0", "mmp_out")}
  lw t0,4(t0)
{ptr("t0", "mmp_out")}
  lw t0,0(t0)
{ptr("t0", "mmp_out")}
  addiu t0,t0,-4928
  lw t0,108(t0)
{ptr("t0", "mmp_out")}
  lw t1,64(t0)
  sw t1,{M_PX}(s1)
  lw t1,68(t0)
  sw t1,{M_PY}(s1)
  lw t1,72(t0)
  sw t1,{M_PZ}(s1)
  addiu v0,zero,1
mmp_out:
  jr ra
  nop

; the nearest safes not yet cracked and reels not yet picked up, into MM_BEST / M_N
mm_pick:
  addiu sp,sp,-16
  sd ra,0(sp)
  lui t0,{hi(BLD_LIST)}
  lw s3,{lo(BLD_LIST)}(t0)
{ptr("s3", "mpk_reels")}
  lw s4,192(s3)
{ptr("s4", "mpk_reels")}
  lw s5,196(s3)
  lui s6,{hi(SAFES)}
  addiu s6,s6,{lo(SAFES)}
  addiu s7,zero,{len(COLL['safes'])}
mpk_s:
  lw t0,0(s6)
  sltu t1,t0,s5
  beq t1,zero,mpk_sn
  addiu t1,zero,24
  mult t1,t0,t1
  addu t1,s4,t1
  lw t2,4(t1)
  lw t3,4(s6)
  bne t2,t3,mpk_sn
  nop
  lw t2,16(t1)
  lui t3,0x1000
  and t2,t2,t3
  bne t2,zero,mpk_sn
  nop
  lwc1 $f0,8(s6)
  lwc1 $f1,12(s6)
{li("a0", MM_DEF_S)}
  jal mm_cand
  nop
mpk_sn:
  addiu s7,s7,-1
  bne s7,zero,mpk_s
  addiu s6,s6,16
mpk_reels:
  lui t0,{hi(REEL_REG)}
  lw s3,{lo(REEL_REG)}(t0)
{ptr("s3", "mpk_out")}
  lw s4,16(s3)
  lw s5,20(s3)
  sltiu t0,s5,1024
  beq t0,zero,mpk_out
  nop
  beq s5,zero,mpk_r0
  nop
{ptr("s4", "mpk_out")}
mpk_r0:
  lui s6,{hi(REELS)}
  addiu s6,s6,{lo(REELS)}
  addiu s7,zero,{len(COLL['film_reels'])}
mpk_r:
  daddu t0,s4,zero
  daddu t1,s5,zero
mpk_f:
  beq t1,zero,mpk_new
  nop
  lw t2,0(t0)
  lw t3,0(s6)
  bne t2,t3,mpk_fn
  nop
  lw t2,4(t0)
  lw t3,4(s6)
  bne t2,t3,mpk_fn
  nop
  lw t2,8(t0)
  lw t3,8(s6)
  bne t2,t3,mpk_fn
  nop
  lw t2,12(t0)
  lw t3,12(s6)
  beq t2,t3,mpk_rn             ; picked up
  nop
mpk_fn:
  addiu t0,t0,24
  beq zero,zero,mpk_f
  addiu t1,t1,-1
mpk_new:
  lwc1 $f0,16(s6)
  lwc1 $f1,20(s6)
{li("a0", MM_DEF_R)}
  jal mm_cand
  nop
mpk_rn:
  addiu s7,s7,-1
  bne s7,zero,mpk_r
  addiu s6,s6,24
mpk_out:
  ld ra,0(sp)
  jr ra
  addiu sp,sp,16

; f0 = x, f1 = z, a0 = def: keep it if it is among the MM_K nearest within MM_R
mm_cand:
  lwc1 $f2,{M_PX}(s1)
  lwc1 $f3,{M_PZ}(s1)
  sub.s $f4,$f0,$f2
  sub.s $f5,$f1,$f3
  abs.s $f6,$f4
  abs.s $f7,$f5
{lif("$f8", MM_R)}
  c.lt.s $f8,$f6
  bc1t mmk_out
  nop
  c.lt.s $f8,$f7
  bc1t mmk_out
  nop
  mul.s $f6,$f4,$f4
  mul.s $f7,$f5,$f5
  add.s $f6,$f6,$f7
  lui t1,{hi(MM_BEST)}
  addiu t1,t1,{lo(MM_BEST)}
  lw t0,{M_N}(s1)
  slti t2,t0,{MM_K}
  bne t2,zero,mmk_room
  nop
  addiu t0,zero,{MM_K - 1}
  lwc1 $f7,{16 * (MM_K - 1)}(t1)
  c.lt.s $f6,$f7
  bc1f mmk_out
  nop
  beq zero,zero,mmk_ins
  nop
mmk_room:
  addiu t2,t0,1
  sw t2,{M_N}(s1)
mmk_ins:
  beq t0,zero,mmk_put
  sll t3,t0,4
  addu t3,t1,t3
  lwc1 $f7,-16(t3)
  c.lt.s $f6,$f7
  bc1f mmk_put
  nop
  lw t4,-16(t3)
  sw t4,0(t3)
  lw t4,-12(t3)
  sw t4,4(t3)
  lw t4,-8(t3)
  sw t4,8(t3)
  lw t4,-4(t3)
  sw t4,12(t3)
  beq zero,zero,mmk_ins
  addiu t0,t0,-1
mmk_put:
  sll t3,t0,4
  addu t3,t1,t3
  swc1 $f6,0(t3)
  swc1 $f0,4(t3)
  swc1 $f1,8(t3)
  sw a0,12(t3)
mmk_out:
  jr ra
  nop

mm_name_ps:
  .word 0x79616c70
  .word 0x735f7265
  .word 0x61747465
  .word 0x00656c62
mm_name_s:
  .word 0x735f6d6d
  .word 0x00656661
mm_name_r:
  .word 0x665f6d6d
  .word 0x006d6c69
"""



def safe_indexes(dump):
    w = lambda a: struct.unpack_from("<I", dump, a)[0]
    lst = w(BLD_LIST)
    arr, n = w(lst + 192), w(lst + 196)
    keys = [w(arr + 24 * i + 4) for i in range(n)]
    return [keys.index(s["key"]) for s in COLL["safes"]]


def fnv16(t):
    h = 2166136261
    for c in t.encode():
        h = ((h ^ c) * 16777619) & 0xFFFFFFFF
    return h & 0xFFFF


def legend_words():
    """Static part of the legend rows; legend() fills in the rest at run time."""
    out = {}
    for k, (text, blk) in enumerate((("Films", 0x50), ("Safes", 0x60))):
        assert len(text) == 5                           # legend() writes length 5
        out[LEG + 16 * k + 4] = STR_VT                  # word 0 is written by legend()
        out[LEG + 16 * k + 8] = LEG + blk
        raw = struct.pack("<4H", 0, len(text), (len(text) + 4 & ~3) - 1, fnv16(text)) + text.encode() + b"\0"
        raw += bytes(-len(raw) % 4)
        for i in range(4, len(raw), 4):                 # word 0 (count, length) by legend()
            out[LEG + blk + i] = struct.unpack_from("<I", raw, i)[0]
    for a, v in ((0x20, TYPE_REEL), (0x2C, TYPE_SAFE), (0x38, 27)):
        out[LEG + a + 4], out[LEG + a + 8] = INT_VT, v
    out[LEG + 0x84], out[LEG + 0x8C] = LEG + 0x10, LEG + 0x2C     # Safes, 13
    out[LEG + 0xA4], out[LEG + 0xAC] = LEG + 0x00, LEG + 0x20     # Films, 14
    out[LEG + 0xC0] = LEG + 0x38                                  # 27
    c = LEG_CODE
    out[c], out[c + 4], out[c + 8] = 0x96, 5, LEG + 0x80          # push Safes row
    out[c + 0xC], out[c + 0x10], out[c + 0x14] = 0x9643, 5, LEG + 0xA0   # InitObject, push Films row
    out[c + 0x18], out[c + 0x1C] = 0x9643, 5                      # InitObject, push Destination row
    out[c + 0x24] = 0x99                                          # jump back
    return out


def data_words(idx):
    out = {DATA: TYPE_REEL, DATA + 4: TYPE_SAFE}
    out.update(legend_words())
    for i, nm in enumerate((b"blip_13\0", b"blip_14\0")):
        out[NAMES + 8 * i], out[NAMES + 8 * i + 4] = struct.unpack("<2I", nm)
    out[DATA + 0x18], out[DATA + 0x1C] = COLOURS
    for i, (s, b) in enumerate(zip(COLL["safes"], idx)):
        a = SAFES + 16 * i
        x, _, z = s["pos"]
        out[a] = b
        out[a + 4] = s["key"]
        out[a + 8] = struct.unpack("<I", struct.pack("<f", x))[0]
        out[a + 12] = struct.unpack("<I", struct.pack("<f", z))[0]
    for i, r in enumerate(COLL["film_reels"]):
        a = REELS + 24 * i
        for k, v in enumerate(struct.unpack("<4I", bytes.fromhex(r["id"]))):
            out[a + 4 * k] = v
        x, _, z = r["pos"]
        out[a + 16] = struct.unpack("<I", struct.pack("<f", x))[0]
        out[a + 20] = struct.unpack("<I", struct.pack("<f", z))[0]
    assert LEG > REELS + 24 * len(COLL["film_reels"]) and LEG_CODE + 0x30 <= CODE
    assert max(out) < CODE and REELS + 24 * len(COLL["film_reels"]) <= CODE
    return out


PNACH = "SLUS-21385_D850707E.pnach"
SECTION = "Map Collectibles"
DESCRIPTION = ("Pause map shows a brown X for every film reel not yet picked up and a pink X "
               "for every safe not yet cracked, with Films and Safes in the map legend. "
               "Bug reports: eeriegoesd.com")


def pnach(words, hooks):
    """Cave words first, hooks last; runtime areas (RT, RT2 and the words legend()
    writes) are never in the file."""
    lines = ["gametitle=The Godfather NTSC-U SLUS-21385 D850707E", "",
             "[%s]" % SECTION, "author=EERIE", "description=" + DESCRIPTION]
    for a in sorted(words):
        assert a < RT
        lines.append("patch=1,EE,%08X,word,%08X" % (a, words[a]))
    for a, o, n in hooks:
        lines.append("patch=1,EE,%08X,word,%08X // %08X" % (a, n, o))
    return "\n".join(l.strip() for l in lines) + "\n"


def build(dump):
    code, labels = assemble(CODE, SRC)
    assert max(code) < RT and LIST + 12 * 200 <= RT2
    words = dict(data_words(safe_indexes(dump)))
    words.update(code)
    hooks = [(a, o, 0x0C000000 | (labels[l] >> 2)) for a, o, l in HOOKS]
    return words, hooks, labels


if __name__ == "__main__" and (len(sys.argv) < 2 or sys.argv[1] != "mmtest"):
    dump = open(os.environ.get("GF_DUMP", "back.bin"), "rb").read()
    words, hooks, labels = build(dump)
    w = lambda a: struct.unpack_from("<I", dump, a)[0]
    for a, o, n in hooks:
        if w(a) not in (o, n):
            print("hook %x: dump has %08x, expected %08x" % (a, w(a), o))
    busy = [hex(a) for a in words if w(a) not in (0, words[a])]
    print("cave words", len(words), "not free:", busy[:5])
    print({k: hex(v) for k, v in labels.items() if k in ("cnt", "ven", "spc")})
    if len(sys.argv) > 1 and sys.argv[1] == "live":
        json.dump({"words": sorted(words.items()), "hooks": hooks}, open("live.json", "w"))
        print("live.json written")
    else:
        out = os.path.join(HERE, "..", "..", "MapCollectibles", PNACH)
        open(out, "w", newline="\n").write(pnach(words, hooks))
        print("wrote", os.path.normpath(out))


# ---------------------------------------------------------------- HUD minimap test
def test_minimap(dump, out="minimap_mc_test.png", frames=3, route=True):
    """Put this patch (and the route patch, when route is True) into the dump, run the
    HUD update hook for a few frames, then the game's own minimap draw (0x3AF660) with
    its draw calls caught, and paint them with the hud001 texture read from the dump."""
    import math
    from emu import Emu
    from PIL import Image
    words, hooks, labels = build(dump)
    e = Emu(bytearray(dump))
    for a, v in words.items():
        e.wr(a, 4, v)
    for a, o, n in hooks:
        assert e.rd(a, 4) in (o, n), hex(a)
        e.wr(a, 4, n)
    if route:
        import importlib.util
        spec = importlib.util.spec_from_file_location("route_build", os.path.join(HERE, "..", "route", "build.py"))
        rb = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rb)
        rcode, rlab = rb.build()
        for a, v in rcode.items():
            e.wr(a, 4, v)
        for a, o, l in rb.HOOKS:
            e.wr(a, 4, 0x0C000000 | (rlab[l] >> 2))

    def cs(a):
        out = b""
        while e.rd(a, 1):
            out += bytes([e.rd(a, 1)])
            a += 1
        return out

    def strcmp(em):
        em.r[2] = 0 if cs(em.r[4]) == cs(em.r[5]) else 1
    e.hooks[0x389E00] = strcmp

    def xform(em):
        f = lambda a: struct.unpack("<f", struct.pack("<I", em.rd(a, 4)))[0]
        a0, a1, a2 = (em.r[i] & 0xFFFFFFFF for i in (4, 5, 6))
        v = [f(a1), f(a1 + 4), f(a1 + 8), 1.0]
        for c in range(3):
            em.wr(a0 + 4 * c, 4, struct.unpack("<I", struct.pack("<f", sum(v[r] * f(a2 + 16 * r + 4 * c) for r in range(4))))[0])
    e.hooks[0x304008] = xform

    def sincos(em):
        a = struct.unpack("<f", struct.pack("<I", em.f[12]))[0]
        em.wr(em.r[4] & 0xFFFFFFFF, 4, struct.unpack("<I", struct.pack("<f", math.sin(a)))[0])
        em.wr(em.r[5] & 0xFFFFFFFF, 4, struct.unpack("<I", struct.pack("<f", math.cos(a)))[0])
    e.hooks[0x42C3B8] = sincos
    calls = []
    IF = 0x60BCC0
    tex = [None]

    def set_state(em):
        if (em.r[4] & 0xFF) == 1:
            tex[0] = em.r[5] & 0xFFFFFFFF

    def get_state(em):
        em.wr(em.r[5] & 0xFFFFFFFF, 4, 0)

    def draw(em):
        a = em.r[5] & 0xFFFFFFFF
        vs = []
        for k in range(em.r[6] & 0xFFFF):
            x, y = struct.unpack("<2f", struct.pack("<2I", em.rd(a + 32 * k, 4), em.rd(a + 32 * k + 4, 4)))
            vs.append((x, y, em.rd(a + 32 * k + 16, 2), em.rd(a + 32 * k + 18, 2), em.rd(a + 32 * k + 24, 4)))
        calls.append((vs, em.r[23] & 0xFFFFFFFF, tex[0]))
    for off, fn in ((16, set_state), (20, get_state), (32, draw)):
        e.hooks[e.rd(IF + off, 4)] = fn
    H = e.rd(0x5C0748, 4)
    mgr = e.rd(H + 992, 4)
    if os.environ.get("GF_NEAR"):        # picture test only: move safe s and film r next to the player
        s_i, r_i = (int(v) for v in os.environ["GF_NEAR"].split(","))
        ent = e.rd(e.rd(e.rd(PLAYER, 4) + 4, 4), 4) - 4928
        pos = e.rd(ent + 108, 4) + 64
        px0 = struct.unpack("<f", struct.pack("<I", e.rd(pos, 4)))[0]
        pz0 = struct.unpack("<f", struct.pack("<I", e.rd(pos + 8, 4)))[0]
        e.wr(SAFES + 16 * s_i + 8, 4, _fb(px0 + 9))
        e.wr(SAFES + 16 * s_i + 12, 4, _fb(pz0 - 7))
        e.wr(REELS + 24 * r_i + 16, 4, _fb(px0 - 11))
        e.wr(REELS + 24 * r_i + 20, 4, _fb(pz0 + 6))
    if os.environ.get("GF_MARK"):        # set the red marker at x,z so the route draws too
        mx, mz = (float(v) for v in os.environ["GF_MARK"].split(","))
        M = e.rd(0x5996C8, 4)
        e.wr(M + 20, 1, 1)
        e.wr(M + 24, 4, _fb(mx))
        e.wr(M + 28, 4, _fb(mz))
        frames = max(frames, 30)
    # the two hooks the HUD update (0x15FE00) makes each frame; 0x162B98 itself (other HUD
    # parts) is left out, the emulator lacks some of its instructions
    e.hooks[0x162B98] = lambda em: None
    for _ in range(frames):
        e.steps = 0
        e.call(labels["mm"], (H,))
        print("minimap X's: steps this frame", e.steps)
        if route:
            e.call(rlab["route_frame"], (H,))
    f = lambda a: struct.unpack("<f", struct.pack("<I", e.rd(a, 4)))[0]
    ns, n = e.rd(MM + M_NS, 4), e.rd(MM + M_N, 4)
    px, pz = f(MM + M_PX), f(MM + M_PZ)
    print("player %.1f %.1f  entries ours %d, shown %d" % (px, pz, ns, n))
    for k in range(ns):
        i = e.rd(MM_SLOTS + 4 * k, 4)
        E = mgr + 44 + 44 * i
        d = e.rd(E + 36, 4)
        print("  entry %3d %s flags %d at %.1f %.1f (%.1f away)" % (
            i, cs(e.rd(d, 4)).decode(), e.rd(E + 40, 1), f(E + 24), f(E + 32),
            math.hypot(f(E + 24) - px, f(E + 32) - pz)))
    # the same list in Python, from the dump
    ref = []
    lst = e.rd(BLD_LIST, 4)
    arr, cnt = e.rd(lst + 192, 4), e.rd(lst + 196, 4)
    for i in range(len(COLL["safes"])):
        a = SAFES + 16 * i
        b = e.rd(a, 4)
        if b < cnt and e.rd(arr + 24 * b + 4, 4) == e.rd(a + 4, 4) and not e.rd(arr + 24 * b + 16, 4) & 0x10000000:
            ref.append(("safe", f(a + 8), f(a + 12)))
    reg = e.rd(REEL_REG, 4)
    ids = {bytes(e.rd(e.rd(reg + 16, 4) + 24 * j + k, 1) for k in range(16)) for j in range(e.rd(reg + 20, 4))}
    for i in range(len(COLL["film_reels"])):
        a = REELS + 24 * i
        if bytes(e.rd(a + k, 1) for k in range(16)) not in ids:
            ref.append(("film", f(a + 16), f(a + 20)))
    near = sorted((math.hypot(x - px, z - pz), k, x, z) for k, x, z in ref
                  if abs(x - px) <= MM_R and abs(z - pz) <= MM_R)[:MM_K]
    print("python: %d safes and films not collected, %d within reach:" % (len(ref), len(near)))
    if os.environ.get("GF_ALL"):
        for k, x, z in ref:
            print("   all: %s %.1f %.1f" % (k, x, z))
    for d, k, x, z in near:
        print("  %s at %.1f %.1f (%.1f away)" % (k, x, z, d))
    mine = sorted((round(f(mgr + 44 + 44 * e.rd(MM_SLOTS + 4 * k, 4) + 24), 2),
                   round(f(mgr + 44 + 44 * e.rd(MM_SLOTS + 4 * k, 4) + 32), 2)) for k in range(n))
    assert mine == sorted((round(x, 2), round(z, 2)) for _, _, x, z in near), "emulator and Python differ"
    print("emulator and Python pick the same ones")
    # draw
    e.steps = 0
    e.call(0x3AF660, (mgr,))
    print("draw steps", e.steps, "quads", len(calls))
    # hud001 from the dump: handle -> header, 256x256 8-bit, palette CSM1
    hdr = e.rd(e.rd(0x1CA64B0, 4), 4) if False else 0x1CA6528
    pal = []
    for i in range(256):
        j = i
        if (i & 0x18) == 8:
            j = i + 8
        elif (i & 0x18) == 16:
            j = i - 8
        pal.append(tuple(e.rd(hdr + 0x498 + 4 * j + k, 1) for k in range(4)))
    pix = bytes(e.rd(hdr + 0x898 + i, 1) for i in range(256 * 256))
    S = 3
    im = Image.new("RGBA", (256 * S, 256 * S), (0, 0, 0, 255))
    px_ = im.load()
    for vs, ent, t in calls:
        if len(vs) != 4:
            continue
        xs = [v[0] for v in vs]
        ys = [v[1] for v in vs]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        # quads here are triangle strips 0-1-2-3; map screen to UV by bilinear on the corners
        (ax, ay, au, av, ac), (bx, by, bu, bv, _), (cx, cy, cu, cv, _), (dx, dy, du, dv, _) = vs
        col = [(ac >> (8 * k)) & 0xFF for k in range(4)]
        for Y in range(int(y0 * S), int(y1 * S) + 1):
            for X in range(int(x0 * S), int(x1 * S) + 1):
                if not (0 <= X < 256 * S and 0 <= Y < 256 * S):
                    continue
                # inverse bilinear is overkill: the minimap quads are axis aligned or rotated
                # squares; use the two triangles 0-1-2 and 1-3-2 with barycentric UVs
                Px, Py = X / S, Y / S
                for (p, q, r) in ((vs[0], vs[1], vs[2]), (vs[1], vs[3], vs[2])):
                    den = (q[1] - r[1]) * (p[0] - r[0]) + (r[0] - q[0]) * (p[1] - r[1])
                    if abs(den) < 1e-9:
                        continue
                    l1 = ((q[1] - r[1]) * (Px - r[0]) + (r[0] - q[0]) * (Py - r[1])) / den
                    l2 = ((r[1] - p[1]) * (Px - r[0]) + (p[0] - r[0]) * (Py - r[1])) / den
                    l3 = 1 - l1 - l2
                    if min(l1, l2, l3) < -1e-6:
                        continue
                    u = (l1 * p[2] + l2 * q[2] + l3 * r[2]) / 4096 * 256
                    v = (l1 * p[3] + l2 * q[3] + l3 * r[3]) / 4096 * 256
                    tc = pal[pix[min(255, int(v)) * 256 + min(255, int(u))]] if t else (128, 128, 128, 128)
                    a = min(1.0, tc[3] / 128 * col[3] / 128)
                    if a <= 0:
                        break
                    rgb = [min(255, int(tc[k] * col[k] / 128)) for k in range(3)]   # GS modulate
                    old = px_[X, Y]
                    px_[X, Y] = tuple(int(old[k] * (1 - a) + rgb[k] * a) for k in range(3)) + (255,)
                    break
    im.save(out)
    print("wrote", out)
    if os.environ.get("GF_SHOT"):
        # paint only our X's onto a real screenshot of the same moment: minimap unit (128, 128)
        # at screen GF_CENTRE, GF_SCALE pixels a unit (1920x1080 Game Mode: 1411,785 and 0.95)
        shot = Image.open(os.environ["GF_SHOT"]).convert("RGB")
        cx, cy = (float(v) for v in os.environ.get("GF_CENTRE", "1411,785").split(","))
        sc = float(os.environ.get("GF_SCALE", "0.95"))
        ours = {e.rd(MM_SLOTS + 4 * k, 4) for k in range(e.rd(MM + M_NS, 4))}
        sp = shot.load()
        for vs, ent, t in calls:
            if ent not in ours:
                continue
            xs = [v[0] for v in vs]
            ys = [v[1] for v in vs]
            for Y in range(int(cy + (min(ys) - 128) * sc), int(cy + (max(ys) - 128) * sc) + 1):
                for X in range(int(cx + (min(xs) - 128) * sc), int(cx + (max(xs) - 128) * sc) + 1):
                    u = ((X - cx) / sc + 128 - min(xs)) / (max(xs) - min(xs))
                    v = ((Y - cy) / sc + 128 - min(ys)) / (max(ys) - min(ys))
                    U = vs[0][2] + u * (vs[3][2] - vs[0][2])
                    V = vs[0][3] + v * (vs[3][3] - vs[0][3])
                    tc = pal[pix[min(255, int(V / 16)) * 256 + min(255, int(U / 16))]]
                    col = [(vs[0][4] >> (8 * k)) & 0xFF for k in range(3)]
                    sp[X, Y] = tuple(min(255, int(tc[k] * col[k] / 128)) for k in range(3))
        box = (int(cx - 140), int(cy - 140), int(cx + 140), int(cy + 140))
        shot.crop(box).resize((560, 560), Image.NEAREST).save(out.replace(".png", "_shot.png"))
        print("wrote", out.replace(".png", "_shot.png"))
    return e


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "mmtest":
    d = open(os.environ.get("GF_DUMP", "back.bin"), "rb").read()
    test_minimap(d, route=os.environ.get("GF_NOROUTE") is None)
