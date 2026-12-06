"""Optimal Squad v3: adds the Keep Formation tickbox under Both and renames the row."""
import struct


def v3(s):
    def rep(old, new):
        nonlocal s
        assert s.count(old) == 1, old
        s = s.replace(old, new)

    # the row opens the menu with the cursor on the first option
    rep("""ochandler:
  jal ocsub
  daddu a0,s0,zero
""", """ochandler:
  daddu a1,zero,zero
  jal ocsub
  daddu a0,s0,zero
""")
    # label id 0x17: the tickbox, drawn from the current setting
    rep("""  sltiu at,t8,3
  beq at,zero,ocl1
""", """  sltiu at,t8,5
  beq at,zero,ocl1
""")
    rep("""  beq t8,at,oclbo
  nop
  lui v0,hi(STR_AB)
""", """  beq t8,at,oclbo
  addiu at,zero,4
  beq t8,at,oclkp
  nop
  lui v0,hi(STR_AB)
""")
    rep("""oclof:
""", """oclkp:
  lui t9,hi(KEEP)
  lw t9,lo(KEEP)(t9)
  lui v0,hi(STR_K0)
  beq t9,zero,oclk0
  addiu v0,v0,lo(STR_K0)
  lui v0,hi(STR_K1)
  addiu v0,v0,lo(STR_K1)
oclk0:
  jr ra
  nop
oclof:
""")
    # Keep Formation ticked: no formation search, the players are picked for the current formation
    rep("""  addiu s6,zero,-1
  daddu s7,zero,zero
  daddu fp,zero,zero
""", """  addiu s6,zero,-1
  daddu s7,zero,zero
  daddu fp,zero,zero
  lui t0,hi(KEEP)
  lw t0,lo(KEEP)(t0)
  beq t0,zero,ocflp
  nop
  addiu s7,zero,255
  addiu a2,zero,255
  jal ocgen
  daddu a3,zero,zero
  jal ocdp
  daddu a0,zero,zero
  beq zero,zero,ockeep
  daddu s6,v0,zero
""")
    rep("""  bne at,zero,ocflp
  nop
  bltz s6,ocret
""", """  bne at,zero,ocflp
  nop
ockeep:
  bltz s6,ocret
""")
    rep("""  daddu a0,s1,zero
  addiu a1,s1,2142
  andi a2,s7,255
  srl a3,s7,8
  jal 0x880230
  daddu t0,zero,zero
""", """  andi a2,s7,255
  addiu at,zero,255
  beq a2,at,ocnoapp
  srl a3,s7,8
  daddu a0,s1,zero
  addiu a1,s1,2142
  jal 0x880230
  daddu t0,zero,zero
ocnoapp:
""")
    # ocgen with family 255 reads the current formation instead of building a preset
    rep("""  daddu a0,zero,zero
  daddu a1,s5,zero
  jal 0x880230
  daddu t0,zero,zero
  daddu s0,zero,zero
oggl:
""", """  addiu at,zero,255
  beq a2,at,ogskip
  daddu a0,zero,zero
  daddu a1,s5,zero
  jal 0x880230
  daddu t0,zero,zero
ogskip:
  daddu s0,zero,zero
oggl:
""")
    # ocsub(a0 screen, a1 cursor row)
    rep("""ocsub:
  addiu sp,sp,-32
  sq ra,0(sp)
  sq s0,16(sp)
  daddu s0,a0,zero
  lui t0,hi(SUB)
  sw s0,lo(SUB)(t0)
  addiu a0,s0,5604
  lui a1,hi(OCLIST)
  addiu a1,a1,lo(OCLIST)
  addiu a2,zero,10
  jal 0x887b40
  lb a3,4(s0)
  addiu a0,s0,5604
  jal 0x887500
  daddu a1,zero,zero
  lq ra,0(sp)
  lq s0,16(sp)
  jr ra
  addiu sp,sp,32
""", """ocsub:
  addiu sp,sp,-48
  sq ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  daddu s0,a0,zero
  daddu s1,a1,zero
  lui t0,hi(SUB)
  sw s0,lo(SUB)(t0)
  addiu a0,s0,5604
  lui a1,hi(OCLIST)
  addiu a1,a1,lo(OCLIST)
  addiu a2,zero,10
  jal 0x887b40
  lb a3,4(s0)
  addiu a0,s0,5604
  jal 0x887500
  daddu a1,s1,zero
  lq ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  jr ra
  addiu sp,sp,48
""")
    # the menu now has four rows; row 3 flips the tickbox and redraws the menu on it
    rep("""  lbu t8,5614(s0)
  addiu at,zero,3
  beq t8,at,oci_in
""", """  lbu t8,5614(s0)
  addiu at,zero,4
  beq t8,at,oci_in
""")
    rep("""oci_ok:
  lbu a1,5613(s0)
  sltiu at,a1,3
  beq at,zero,oci_back
""", """oci_ok:
  lbu a1,5613(s0)
  addiu at,zero,3
  beq a1,at,oci_tog
  sltiu at,a1,3
  beq at,zero,oci_back
""")
    # after an option runs, stay in the menu with the cursor on that option
    rep("""  nop
  jal ocmain
  daddu a0,s0,zero
oci_back:
""", """  nop
  sw a1,16(sp)
  jal ocmain
  daddu a0,s0,zero
  lw a1,16(sp)
  jal ocsub
  daddu a0,s0,zero
  beq zero,zero,oci_ret
  daddu v0,zero,zero
oci_back:
""")
    # the menu title id (0x16) is the game's "Settings List" in the Team menu: only swap it in our menu
    rep("""  addiu t9,t9,11
  beq a0,t9,oclof
  addiu t8,t9,-3
""", """  addiu t8,t9,8
""")
    rep("""  beq t8,at,oclkp
  nop
""", """  beq t8,at,oclkp
  addiu at,zero,3
  beq t8,at,oclof
  nop
""")
    s += """
oci_tog:
  lui t0,hi(KEEP)
  lw t1,lo(KEEP)(t0)
  sltiu t1,t1,1
  sw t1,lo(KEEP)(t0)
  daddu a0,s0,zero
  jal ocsub
  addiu a1,zero,3
  beq zero,zero,oci_ret
  daddu v0,zero,zero
"""
    return s


def data():
    b = bytearray(0x180 - 0xC0)
    put = lambda a, t: b.__setitem__(slice(a - 0xC0, a - 0xC0 + len(t)), t)
    put(0xC0, b"Optimal Squad\0")
    put(0xE0, bytes([0, 2, 1, 1, 3, 3, 4, 5, 5, 6, 7, 7, 8, 9, 9, 10, 11]))
    put(0x100, struct.pack("<8H", 2136, 2137, 2138, 2139, 2140, 2141, 2006, 2007))
    put(0x120, b"Optimal Ability\0")
    put(0x130, b"Optimal Condition\0")
    put(0x144, b"Both\0")
    put(0x150, bytes([0x16, 0x13, 0x14, 0x15, 0x17, 0x24]))
    put(0x158, b"[ ] Keep Formation\0")
    put(0x16C, b"[x] Keep Formation\0")
    return [(0xF00C0 + i, struct.unpack_from("<I", b, i)[0]) for i in range(0, len(b), 4)]
