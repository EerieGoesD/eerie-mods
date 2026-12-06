"""Optimal Formation v2: the row opens Optimal Ability / Optimal Condition / Both."""
import struct


def v2(s):
    def rep(old, new):
        nonlocal s
        assert s.count(old) == 1, old
        s = s.replace(old, new)

    # Optimal Formation row now opens the three-option menu
    rep("""ochandler:
  jal ocmain
  daddu a0,s0,zero
""", """ochandler:
  jal ocsub
  daddu a0,s0,zero
""")
    # labels: the row, the menu title and the three options (options only while the menu is open)
    rep("""oclabel:
  lui t9,0x3c
  ori t9,t9,0x0b
  bne a0,t9,ocl1
  nop
  lui v0,hi(STR2)
  jr ra
  addiu v0,v0,lo(STR2)
ocl1:
  j 0x1f03d0
  nop
""", """oclabel:
  lui t9,0x3c
  ori t9,t9,0x0b
  beq a0,t9,oclof
  addiu t9,t9,11
  beq a0,t9,oclof
  addiu t8,t9,-3
  subu t8,a0,t8
  sltiu at,t8,3
  beq at,zero,ocl1
  lui t9,hi(SUB)
  lw t9,lo(SUB)(t9)
  beq t9,zero,ocl1
  addiu at,zero,1
  beq t8,at,oclco
  addiu at,zero,2
  beq t8,at,oclbo
  nop
  lui v0,hi(STR_AB)
  jr ra
  addiu v0,v0,lo(STR_AB)
oclco:
  lui v0,hi(STR_CO)
  jr ra
  addiu v0,v0,lo(STR_CO)
oclbo:
  lui v0,hi(STR_BO)
  jr ra
  addiu v0,v0,lo(STR_BO)
oclof:
  lui v0,hi(STR2)
  jr ra
  addiu v0,v0,lo(STR2)
ocl1:
  j 0x1f03d0
  nop
""")
    # ocmain(a0 screen, a1 mode): remember the mode
    rep("""  daddu s0,a0,zero
  addiu s1,s0,664
  lbu t0,1994(s1)
""", """  daddu s0,a0,zero
  lui t0,hi(OCMODE)
  sw a1,lo(OCMODE)(t0)
  addiu s1,s0,664
  lbu t0,1994(s1)
""")
    # each player's score depends on the mode
    rep("""  daddu s6,v0,zero
  jal ocovr
  daddu a0,s6,zero
""", """  daddu s6,v0,zero
  daddu a1,s3,zero
  jal ocweight
  daddu a0,s6,zero
""")
    s += """
; ocweight(a0 stats, a1 roster index) with the caller's s0 = screen, s1 = team.
; mode 0 Optimal Ability: Overall. mode 1 Optimal Condition: form first (red up arrow best),
; Overall breaks ties. mode 2 Both: Overall of the form-adjusted stats the match will use,
; read from the game's own match-player record (found by matching the base stats copy in it).
ocweight:
  addiu sp,sp,-64
  sq ra,0(sp)
  sq s2,16(sp)
  sq s3,32(sp)
  sq s4,48(sp)
  daddu s2,a0,zero
  daddu s3,a1,zero
  lui t0,hi(OCMODE)
  lw s4,lo(OCMODE)(t0)
  addiu at,zero,2
  bne s4,at,owbase
  nop
  lbu t0,0(s0)
  lui t1,hi(RECBASE)
  addiu t1,t1,lo(RECBASE)
  addiu t2,zero,26752
  mult t2,t0,t2
  addu t1,t1,t2
  daddu t3,zero,zero
owlp:
  daddu t4,zero,zero
owcmp:
  addu t5,t1,t4
  lbu t6,119(t5)
  addu t7,s2,t4
  lbu t7,0(t7)
  bne t6,t7,ownext
  addiu t4,t4,1
  slti at,t4,24
  bne at,zero,owcmp
  nop
  jal ocovr
  addiu a0,t1,79
  beq zero,zero,owret
  nop
ownext:
  addiu t3,t3,1
  slti at,t3,32
  bne at,zero,owlp
  addiu t1,t1,836
owbase:
  jal ocovr
  daddu a0,s2,zero
  addiu at,zero,1
  bne s4,at,owret
  nop
  addu t0,s1,s3
  lbu t0,352(t0)
  sltiu at,t0,5
  beq at,zero,owret
  addiu t1,zero,4
  subu t1,t1,t0
  addiu t2,zero,1000
  mult t1,t1,t2
  addu v0,v0,t1
owret:
  lq ra,0(sp)
  lq s2,16(sp)
  lq s3,32(sp)
  lq s4,48(sp)
  jr ra
  addiu sp,sp,64

; ocsub(a0 screen): swap the menu for Optimal Ability / Optimal Condition / Both
ocsub:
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

; ocback(a0 screen): leave the three-option menu; the game rebuilds its own menu with
; the cursor back on Optimal Formation
ocback:
  lui t0,hi(SUB)
  sw zero,lo(SUB)(t0)
  sb zero,2(a0)
  lbu t1,14(a0)
  addu t1,t1,a0
  addiu t2,zero,9
  jr ra
  sb t2,9(t1)

; ocinput: wraps the formation menu's input call (0x887cc0), with s0 = screen
ocinput:
  addiu sp,sp,-32
  sq ra,0(sp)
  jal 0x887cc0
  nop
  lui t9,hi(SUB)
  lw t9,lo(SUB)(t9)
  bne t9,s0,oci_ret
  nop
  lbu t8,5614(s0)
  addiu at,zero,3
  beq t8,at,oci_in
  nop
  lui t9,hi(SUB)
  beq zero,zero,oci_ret
  sw zero,lo(SUB)(t9)
oci_in:
  addiu at,zero,2
  beq v0,at,oci_ok
  addiu at,zero,1
  bne v0,at,oci_ret
  nop
  beq zero,zero,oci_back
  nop
oci_ok:
  lbu a1,5613(s0)
  sltiu at,a1,3
  beq at,zero,oci_back
  nop
  jal ocmain
  daddu a0,s0,zero
oci_back:
  jal ocback
  daddu a0,s0,zero
  daddu v0,zero,zero
oci_ret:
  lq ra,0(sp)
  jr ra
  addiu sp,sp,32
"""
    return s


def data():
    b = bytearray(0x150 - 0xC0)
    put = lambda a, t: b.__setitem__(slice(a - 0xC0, a - 0xC0 + len(t)), t)
    put(0xC0, b"Optimal Formation\0")
    put(0xE0, bytes([0, 2, 1, 1, 3, 3, 4, 5, 5, 6, 7, 7, 8, 9, 9, 10, 11]))
    put(0x100, struct.pack("<8H", 2136, 2137, 2138, 2139, 2140, 2141, 2006, 2007))
    put(0x120, b"Optimal Ability\0")
    put(0x130, b"Optimal Condition\0")
    put(0x144, b"Both\0")
    b += bytes([0x16, 0x13, 0x14, 0x15, 0x24, 0, 0, 0])
    return [(0xF00C0 + i, struct.unpack_from("<I", b, i)[0]) for i in range(0, len(b), 4)]
