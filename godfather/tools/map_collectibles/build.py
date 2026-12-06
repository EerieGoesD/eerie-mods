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

HOOKS = [  # (address, original word, new word label)
    (0x2CE69C, 0x0C11ADA0, "cnt"),   # jal 0x46B680 in GetNumOfBuildings
    (0x2CE94C, 0x0C048A4A, "ven"),   # jal 0x122928 in GetVenueInfo
    (0x2CE700, 0x0C048A4A, "spc"),   # jal 0x122928 in GetSpecialBuildingInfo
    (0x45CF30, 0x0C111FDC, "unl"),   # jal 0x447F70, the movie unload, when a movie closes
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


if __name__ == "__main__":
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
