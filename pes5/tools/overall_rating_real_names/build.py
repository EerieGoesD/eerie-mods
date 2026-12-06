import struct, sys
sys.path.insert(0, ".")
from asm import assemble
from mips import dis, word

FLAG = 0x000F0000
STR = 0x000F0010
CODE = 0x000F1000
BUF = 0x000F0040
STR2 = 0x000F00C0
CATTAB = 0x000F00E0
REFTAB = 0x000F0100
OCB = 0x00090000

GET_STAT = 0x2573f0
TEXT_LOOKUP = 0x1f03d0

cave_src = f"""
; ---- set_row hook: remaps which stat each preview row shows ----
setrow:
  beq a0,zero,done
  nop
  lw t0,0(a0)
  beq t0,zero,done
  nop
  lw t1,32(t0)
  subu t2,a0,t1
  addiu t3,zero,80
  divu t2,t3
  mflo t4
  lui t9,hi({FLAG})
  ; edit list (31 rows): row 0 = Overall, row r = stat r-1
  lh t8,28(t0)
  addiu t7,zero,31
  bne t8,t7,notedit
  nop
  bne a1,zero,done
  nop
  beq t4,zero,editov
  nop
  beq zero,zero,done
  addiu a2,t4,-1
editov:
  beq zero,zero,done
  addiu a2,zero,30
notedit:
  bne a1,zero,nt0
  nop
  sltiu at,a2,30
  beq at,zero,clr
  addiu t5,t4,-1
  beq a2,t5,page1
  addiu t5,t4,17
  beq a2,t5,page2
  nop
clr:
  beq zero,zero,done
  sw zero,lo({FLAG})(t9)
page1:
  addiu t6,zero,1
  sw t6,lo({FLAG})(t9)
  bne t4,t6,p1rest
  nop
  beq zero,zero,done
  addiu a2,zero,30
p1rest:
  beq zero,zero,done
  addiu a2,a2,-1
page2:
  addiu t6,zero,2
  sw t6,lo({FLAG})(t9)
  beq zero,zero,done
  addiu a2,a2,-1
nt0:
  lw t6,lo({FLAG})(t9)
  addiu t7,zero,2
  bne t6,t7,clr
  addiu t7,zero,4
  bne a1,t7,nt7
  addiu t7,zero,13
  bne t4,t7,clr
  nop
  daddu a1,zero,zero
  beq zero,zero,done
  addiu a2,zero,29
nt7:
  addiu t7,zero,7
  bne a1,t7,clr
  addiu t7,zero,14
  bne t4,t7,done
  nop
  addiu a1,zero,4
  beq zero,zero,done
  daddu a2,zero,zero
done:
  addiu sp,sp,-64
  j 0x2d56f8
  sd ra,48(sp)

; ---- get_stat extension: index 30 = Overall (rounded average of the 26 main stats) ----
overall:
  addiu v0,zero,30
  bne a1,v0,ret0
  nop
  addiu sp,sp,-64
  sq ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  daddu s0,a0,zero
  daddu s1,zero,zero
  daddu s2,zero,zero
loop:
  daddu a0,s0,zero
  jal {GET_STAT}
  daddu a1,s1,zero
  addu s2,s2,v0
  addiu s1,s1,1
  slti at,s1,26
  bne at,zero,loop
  nop
  addiu s2,s2,13
  addiu at,zero,26
  divu s2,at
  mflo v0
  lq ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  jr ra
  addiu sp,sp,64
ret0:
  jr ra
  daddu v0,zero,zero

; ---- label hook: text id 0 (only used by index 30) -> "Overall" ----
label:
  bne a0,zero,golabel
  nop
  lui v0,hi({STR})
  jr ra
  addiu v0,v0,lo({STR})
golabel:
  j {TEXT_LOOKUP}
  nop

; ---- edit list: cursor -> stat (cursor 1 = Overall, cursor c = stat c-2) ----
mapidx:
  lui v0,0xc9
  lw v0,-13776(v0)
  addiu at,zero,1
  bne v0,at,mi2
  addiu s2,v0,-2
  addiu s2,zero,30
mi2:
  jr ra
  nop

; ---- edit list opened: move Default down one row, extend the grey panels one row ----
fixlayout:
  lw t0,8(s3)
  lw t0,4(t0)
  lw t0,8(t0)
  lh t1,6(t0)
  addiu t2,zero,6736
  bne t1,t2,fx1
  nop
  addiu t2,zero,7024
  sh t2,6(t0)
fx1:
  lw t0,4(s3)
  lw t0,16(t0)
  lw t0,28(t0)
  lw t3,24(t0)
  lw t4,28(t0)
  lw t3,16(t3)
  lw t4,16(t4)
  addiu t2,zero,4608
  addiu t5,zero,4896
  lh t1,2(t3)
  bne t1,t2,fx2
  nop
  sh t5,2(t3)
  sh t5,14(t3)
fx2:
  lh t1,2(t4)
  bne t1,t2,fx3
  nop
  sh t5,2(t4)
  sh t5,14(t4)
fx3:
  jr ra
  lw v0,4(s3)

; ---- team select: name + " | OVR NN" (rounded average Overall of the starting eleven, roster slots 0-10) ----
teamname:
  addiu sp,sp,-128
  sq ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  sq s3,64(sp)
  sq s4,80(sp)
  sq s5,96(sp)
  jal 0x220930
  daddu s0,a0,zero
  daddu s1,v0,zero
  beq s1,zero,tnout
  nop
  sh s0,112(sp)
  sb zero,114(sp)
  addiu a0,sp,112
  jal 0x225790
  addiu a1,sp,114
  addiu at,zero,3
  beq v0,at,tnout
  addiu s3,zero,11
  bne v0,zero,tncnt
  nop
  addiu s3,zero,11
tncnt:
  daddu s2,zero,zero
  daddu s4,zero,zero
  daddu s5,zero,zero
tnlp:
  daddu a0,s0,zero
  jal 0x225660
  daddu a1,s2,zero
  beq v0,zero,tnnx
  nop
  jal 0x224480
  daddu a0,v0,zero
  beq v0,zero,tnnx
  daddu a0,v0,zero
  jal {GET_STAT}
  addiu a1,zero,30
  addu s4,s4,v0
  addiu s5,s5,1
tnnx:
  addiu s2,s2,1
  slt at,s2,s3
  bne at,zero,tnlp
  nop
  beq s5,zero,tnout
  sll t0,s4,1
  addu t0,t0,s5
  sll t1,s5,1
  divu t0,t1
  mflo s4
  lui t2,hi({BUF})
  addiu t2,t2,lo({BUF})
  daddu t3,s1,zero
  addiu t5,t2,40
tncp:
  lbu t4,0(t3)
  beq t4,zero,tncpd
  addiu t3,t3,1
  sb t4,0(t2)
  addiu t2,t2,1
  bne t2,t5,tncp
  nop
tncpd:
  addiu t4,zero,32
  sb t4,0(t2)
  sb t4,2(t2)
  sb t4,6(t2)
  addiu t4,zero,124
  sb t4,1(t2)
  addiu t4,zero,79
  sb t4,3(t2)
  addiu t4,zero,86
  sb t4,4(t2)
  addiu t4,zero,82
  sb t4,5(t2)
  addiu t2,t2,7
  addiu t6,zero,10
  divu s4,t6
  mflo t7
  mfhi t8
  beq t7,zero,tnone
  addiu t7,t7,48
  sb t7,0(t2)
  addiu t2,t2,1
tnone:
  addiu t8,t8,48
  sb t8,0(t2)
  sb zero,1(t2)
  lui s1,hi({BUF})
  addiu s1,s1,lo({BUF})
tnout:
  daddu v0,s1,zero
  lq ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  lq s3,64(sp)
  lq s4,80(sp)
  lq s5,96(sp)
  jr ra
  addiu sp,sp,128

; ---- formation stats panel: Overall row on page 7, Aggression moved to the top of page 8 ----
fmfill:
  addiu sp,sp,-80
  sq ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  sq s3,64(sp)
  daddu s0,a0,zero
  daddu s1,a1,zero
  jal 0x88cab0
  daddu s3,a3,zero
  addiu at,zero,7
  beq s3,at,fmp7
  addiu at,zero,8
  bne s3,at,fmret
  nop
  addiu t0,s0,28
fm8lp:
  lw t1,0(t0)
  sw t1,4(t0)
  bne t0,s0,fm8lp
  addiu t0,t0,-4
  beq zero,zero,fmset
  addiu s3,zero,22
fmp7:
  addiu t0,s0,88
  addiu t2,s0,4
fm7lp:
  lw t1,0(t0)
  sw t1,4(t0)
  bne t0,t2,fm7lp
  addiu t0,t0,-4
  addiu s3,zero,30
  addiu s0,s0,4
fmset:
  lw a0,0(s1)
  beq a0,zero,fmret
  nop
  jal {GET_STAT}
  daddu a1,s3,zero
  daddu s2,v0,zero
  lw a0,4(s1)
  beq a0,zero,fmnob
  addiu v0,zero,255
  jal {GET_STAT}
  daddu a1,s3,zero
fmnob:
  daddu a0,s0,zero
  addiu a1,zero,3
  daddu a2,s2,zero
  jal 0x88f050
  daddu a3,v0,zero
fmret:
  lq ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  lq s3,64(sp)
  jr ra
  addiu sp,sp,80

; ---- formation stats panel labels: name number 254 = "Overall" ----
fmlabel:
  addiu at,zero,254
  bne a0,at,fml1
  lui v0,0x8a
  lui v0,hi({STR})
  jr ra
  addiu v0,v0,lo({STR})
fml1:
  j 0x88a378
  sll v1,a0,2

; ---- Master League team select: the team name function 0x220930 (main program, always loaded)
; adds the OVR when the team select code (0xAD0000-0xAE2000) calls it through the ML name helper
; 0x9185F0 and then writes the name label with format 7 (0x92C9A0). That covers every place the
; label is written, including when the screen opens, however early the screen asks for the name.
tnhook:
  lui t9,0xad
  sltu t8,ra,t9
  bne t8,zero,tnorig
  lui t9,0xae
  ori t9,t9,0x2000
  sltu t8,ra,t9
  beq t8,zero,tnorig
  nop
  lw t9,-8(ra)
  lui t8,0x0c24
  ori t8,t8,0x617c
  beq t9,t8,tnchk
  nop
  lui t8,0x0c03
  ori t8,t8,0xc52e
  bne t9,t8,tnorig
  nop
  ; called straight from a site hooked by an older version (still in old save states)
  daddu a1,zero,zero
  daddu a2,zero,zero
  daddu a3,a0,zero
tnchk:
  lw t9,8(ra)
  lui t8,0x0c24
  ori t8,t8,0xb268
  bne t9,t8,tnorig
  nop
  lw t9,12(ra)
  lui t8,0x2405
  ori t8,t8,0x0007
  bne t9,t8,tnorig
  nop
  j teamname
  nop
tnorig:
  j 0x220940
  nop

; ---- Optimal Formation: formation menu row 9 (was Controls). Picks the formation variant whose
; best eligible starting eleven has the highest total Overall, applies it and reorders the
; line-up. Work buffers live at OCB (free RAM below the program).
ochandler:
  jal ocmain
  daddu a0,s0,zero
  j 0x89de08
  nop

oclabel:
  lui t9,0x3c
  ori t9,t9,0x0b
  bne a0,t9,ocl1
  nop
  lui v0,hi({STR2})
  jr ra
  addiu v0,v0,lo({STR2})
ocl1:
  j 0x1f03d0
  nop

ocmain:
  addiu sp,sp,-176
  sq ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  sq s3,64(sp)
  sq s4,80(sp)
  sq s5,96(sp)
  sq s6,112(sp)
  sq s7,128(sp)
  sq fp,144(sp)
  daddu s0,a0,zero
  addiu s1,s0,664
  lbu t0,1994(s1)
  bne t0,zero,ocret
  nop
  lbu s2,4(s1)
  sltiu at,s2,33
  bne at,zero,occ0
  nop
  addiu s2,zero,32
occ0:
  daddu s3,zero,zero
  daddu s4,zero,zero
  lui s5,hi({OCB})
  addiu s5,s5,lo({OCB})
occlp:
  slt at,s3,s2
  beq at,zero,occd
  sll t0,s3,1
  addu t0,t0,s1
  lhu a0,900(t0)
  beq a0,zero,occnx
  lbu t1,1990(s1)
  bne t1,zero,occok
  addu t2,s1,s3
  lbu t1,224(t2)
  beq t1,zero,occnx
  lbu t1,192(t2)
  beq t1,zero,occnx
  nop
occok:
  jal 0x224480
  nop
  beq v0,zero,occnx
  daddu s6,v0,zero
  jal ocovr
  daddu a0,s6,zero
  lbu t0,3(s6)
  srl t0,t0,6
  andi t0,t0,3
  lbu t1,7(s6)
  srl t1,t1,4
  sll t1,t1,2
  or t0,t0,t1
  lbu t1,11(s6)
  srl t1,t1,4
  sll t1,t1,6
  or t0,t0,t1
  lbu t1,15(s6)
  srl t1,t1,4
  andi t1,t1,3
  sll t1,t1,10
  or t0,t0,t1
  beq t0,zero,occnx
  addu t1,s5,s4
  sb s3,256(t1)
  sll t2,s4,2
  addu t2,t2,s5
  sw v0,384(t2)
  sw t0,512(t2)
  addiu s4,s4,1
occnx:
  beq zero,zero,occlp
  addiu s3,s3,1
occd:
  slti at,s4,11
  bne at,zero,ocret
  nop
  addiu s6,zero,-1
  daddu s7,zero,zero
  daddu fp,zero,zero
ocflp:
  sll t0,fp,2
  lui t1,0x8a
  addu t1,t1,t0
  lw s3,3584(t1)
ocvlp:
  lbu a2,0(s3)
  sltiu at,a2,21
  beq at,zero,ocfnx
  nop
  jal ocgen
  lbu a3,1(s3)
  jal ocdp
  daddu a0,zero,zero
  slt at,s6,v0
  beq at,zero,ocvnx
  nop
  daddu s6,v0,zero
  lbu t0,0(s3)
  lbu t1,1(s3)
  sll t1,t1,8
  or s7,t0,t1
ocvnx:
  beq zero,zero,ocvlp
  addiu s3,s3,3
ocfnx:
  addiu fp,fp,1
  slti at,fp,8
  bne at,zero,ocflp
  nop
  bltz s6,ocret
  nop
  ; rerun the winner with the choice table and walk it back
  andi a2,s7,255
  jal ocgen
  srl a3,s7,8
  jal ocdp
  addiu a0,zero,1
  bne v0,s6,ocret
  nop
  lw t0,848(s5)
  addiu t0,t0,-1
  addiu t1,s4,-1
obt:
  bltz t1,obtd
  addu t2,s5,t1
  addiu t3,zero,255
  sb t3,896(t2)
  sll t4,t1,10
  addu t4,t4,s5
  addu t4,t4,t0
  lbu t5,12288(t4)
  sltiu at,t5,12
  beq at,zero,obtn
  nop
  sb t5,896(t2)
  sll t6,t5,2
  addu t6,t6,s5
  lw t6,800(t6)
  subu t0,t0,t6
obtn:
  beq zero,zero,obt
  addiu t1,t1,-1
obtd:
  bne t0,zero,ocret
  nop
  ; position p gets the first unused player picked for its category
  daddu t0,zero,zero
opl:
  addu t1,s5,t0
  lbu t2,768(t1)
  daddu t3,zero,zero
opf:
  slt at,t3,s4
  beq at,zero,ocret
  addu t4,s5,t3
  lbu t5,896(t4)
  bne t5,t2,opfn
  nop
  addiu t5,zero,254
  sb t5,896(t4)
  lbu t5,256(t4)
  beq zero,zero,opd
  sb t5,960(t1)
opfn:
  beq zero,zero,opf
  addiu t3,t3,1
opd:
  addiu t0,t0,1
  slti at,t0,11
  bne at,zero,opl
  nop
  ; old order, then the rest of the new order (everyone else, old order kept)
  daddu t0,zero,zero
oso:
  addu t1,s1,t0
  lbu t2,2034(t1)
  addu t3,s5,t0
  sb t2,992(t3)
  addiu t0,t0,1
  slti at,t0,32
  bne at,zero,oso
  nop
  addiu t0,zero,11
  daddu t1,zero,zero
orl:
  addu t2,s5,t1
  lbu t3,992(t2)
  daddu t4,zero,zero
orc:
  addu t5,s5,t4
  lbu t6,960(t5)
  beq t6,t3,orskip
  addiu t4,t4,1
  slti at,t4,11
  bne at,zero,orc
  nop
  slti at,t0,32
  beq at,zero,ocret
  addu t5,s5,t0
  sb t3,960(t5)
  addiu t0,t0,1
orskip:
  addiu t1,t1,1
  slti at,t1,32
  bne at,zero,orl
  nop
  addiu at,zero,32
  bne t0,at,ocret
  nop
  ; apply the formation to the team (same call the game makes on Set formation)
  daddu a0,s1,zero
  addiu a1,s1,2142
  andi a2,s7,255
  srl a3,s7,8
  jal 0x880230
  daddu t0,zero,zero
  ; kickers and captain: a starter who leaves hands his duty to whoever takes his position
  daddu s2,zero,zero
okl:
  sll t1,s2,1
  lui t2,hi({REFTAB})
  addu t2,t2,t1
  lhu t2,lo({REFTAB})(t2)
  addu t2,t2,s1
  lbu t3,0(t2)
  daddu t4,zero,zero
okf:
  addu t5,s5,t4
  lbu t6,992(t5)
  beq t6,t3,okfound
  nop
  addiu t4,t4,1
  slti at,t4,11
  bne at,zero,okf
  nop
  beq zero,zero,oknx
  nop
okfound:
  daddu t7,zero,zero
okn:
  addu t5,s5,t7
  lbu t6,960(t5)
  beq t6,t3,oknx
  addiu t7,t7,1
  slti at,t7,11
  bne at,zero,okn
  nop
  addu t5,s5,t4
  lbu t6,960(t5)
  sb t6,0(t2)
oknx:
  addiu s2,s2,1
  slti at,s2,8
  bne at,zero,okl
  nop
  ; write the new order
  daddu t0,zero,zero
owo:
  addu t1,s5,t0
  lbu t2,960(t1)
  addu t3,s1,t0
  sb t2,2034(t3)
  addiu t0,t0,1
  slti at,t0,32
  bne at,zero,owo
  nop
  ; redraw (same calls the game makes after Set formation)
  addiu a0,s0,6296
  jal 0x895af0
  daddu a1,s1,zero
  addiu a0,s0,3320
  jal 0x874260
  daddu a1,s1,zero
  jal 0x324ee0
  daddu a0,s0,zero
ocret:
  lq ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  lq s3,64(sp)
  lq s4,80(sp)
  lq s5,96(sp)
  lq s6,112(sp)
  lq s7,128(sp)
  lq fp,144(sp)
  jr ra
  addiu sp,sp,176

; ocgen(a2 family, a3 level): build that variant on a copy of block 0, then the category of
; each of the 11 positions into CATS (OCB+768). Uses the caller's s1 (team) and s5 (OCB).
ocgen:
  addiu sp,sp,-48
  sq ra,0(sp)
  sq s0,16(sp)
  daddu t0,zero,zero
ogcp:
  addu t1,s1,t0
  lbu t2,2142(t1)
  addu t3,s5,t0
  sb t2,0(t3)
  addiu t0,t0,1
  slti at,t0,171
  bne at,zero,ogcp
  nop
  daddu a0,zero,zero
  daddu a1,s5,zero
  jal 0x880230
  daddu t0,zero,zero
  daddu s0,zero,zero
oggl:
  addu t0,s5,s0
  jal 0x2981a0
  lbu a0,21(t0)
  lui t1,hi({CATTAB})
  addu t1,t1,v0
  lbu t1,lo({CATTAB})(t1)
  addu t0,s5,s0
  sb t1,768(t0)
  addiu s0,s0,1
  slti at,s0,11
  bne at,zero,oggl
  nop
  lq ra,0(sp)
  lq s0,16(sp)
  jr ra
  addiu sp,sp,48

; ocdp(a0 store): best total Overall for the categories in CATS using the s4 players at OCB,
; or -1 when some position has nobody who can play it. a0 != 0 also fills the choice table.
ocdp:
  addiu sp,sp,-64
  sq ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  daddu s2,a0,zero
  daddu t0,zero,zero
odz:
  addu t1,s5,t0
  sb zero,784(t1)
  addiu t0,t0,1
  slti at,t0,12
  bne at,zero,odz
  nop
  daddu t0,zero,zero
odc:
  addu t1,s5,t0
  lbu t2,768(t1)
  addu t3,s5,t2
  lbu t4,784(t3)
  addiu t4,t4,1
  sb t4,784(t3)
  addiu t0,t0,1
  slti at,t0,11
  bne at,zero,odc
  nop
  addiu t5,zero,1
  daddu t0,zero,zero
odw:
  sll t1,t0,2
  addu t1,t1,s5
  sw t5,800(t1)
  addu t2,s5,t0
  lbu t2,784(t2)
  addiu t2,t2,1
  mult t5,t5,t2
  addiu t0,t0,1
  slti at,t0,12
  bne at,zero,odw
  nop
  sw t5,848(s5)
  slti at,t5,1025
  beq at,zero,odfail
  daddu s0,t5,zero
  daddu t0,zero,zero
odcap:
  daddu t6,zero,zero
  daddu t1,zero,zero
odck:
  addu t2,s5,t1
  lbu t3,784(t2)
  beq t3,zero,odcn
  sll t4,t1,2
  addu t4,t4,s5
  lw t4,800(t4)
  divu t0,t4
  mflo t7
  addiu t8,t3,1
  divu t7,t8
  mfhi t7
  sltu at,t7,t3
  beq at,zero,odcn
  addiu t9,zero,1
  sllv t9,t9,t1
  or t6,t6,t9
odcn:
  addiu t1,t1,1
  slti at,t1,12
  bne at,zero,odck
  nop
  sll t2,t0,1
  addu t2,t2,s5
  sh t6,8192(t2)
  sll t2,t0,2
  addu t2,t2,s5
  addiu t3,zero,-1
  sw t3,4096(t2)
  addiu t0,t0,1
  slt at,t0,s0
  bne at,zero,odcap
  nop
  sw zero,4096(s5)
  daddu s1,zero,zero
odpi:
  slt at,s1,s4
  beq at,zero,odpd
  sll t0,s1,2
  addu t0,t0,s5
  lw t8,384(t0)
  lw t9,512(t0)
  sll t7,s1,10
  addu t7,t7,s5
  addiu t7,t7,12288
  addiu t0,s0,-1
odps:
  beq s2,zero,odp1
  addiu t1,zero,255
  addu t2,t7,t0
  sb t1,0(t2)
odp1:
  sll t1,t0,2
  addu t1,t1,s5
  lw t2,4096(t1)
  bltz t2,odpn
  sll t3,t0,1
  addu t3,t3,s5
  lhu t3,8192(t3)
  and t3,t3,t9
  beq t3,zero,odpn
  addu t2,t2,t8
  daddu t4,zero,zero
odpk:
  andi t5,t3,1
  beq t5,zero,odpkn
  sll t5,t4,2
  addu t5,t5,s5
  lw t5,800(t5)
  addu t5,t5,t0
  sll t6,t5,2
  addu t6,t6,s5
  lw a0,4096(t6)
  slt at,a0,t2
  beq at,zero,odpkn
  nop
  sw t2,4096(t6)
  beq s2,zero,odpkn
  addu t6,t7,t5
  sb t4,0(t6)
odpkn:
  srl t3,t3,1
  bne t3,zero,odpk
  addiu t4,t4,1
odpn:
  bne t0,zero,odps
  addiu t0,t0,-1
  beq zero,zero,odpi
  addiu s1,s1,1
odpd:
  addiu t0,s0,-1
  sll t0,t0,2
  addu t0,t0,s5
  beq zero,zero,odret
  lw v0,4096(t0)
odfail:
  addiu v0,zero,-1
odret:
  lq ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  jr ra
  addiu sp,sp,64

; ocovr(a0 stats): rounded average of the 26 main stats, so Optimal Formation works without Overall Rating
ocovr:
  addiu sp,sp,-64
  sq ra,0(sp)
  sq s0,16(sp)
  sq s1,32(sp)
  sq s2,48(sp)
  daddu s0,a0,zero
  daddu s1,zero,zero
  daddu s2,zero,zero
ocvl:
  daddu a0,s0,zero
  jal {GET_STAT}
  daddu a1,s1,zero
  addu s2,s2,v0
  addiu s1,s1,1
  slti at,s1,26
  bne at,zero,ocvl
  nop
  addiu s2,s2,13
  addiu at,zero,26
  divu s2,at
  mflo v0
  lq ra,0(sp)
  lq s0,16(sp)
  lq s1,32(sp)
  lq s2,48(sp)
  jr ra
  addiu sp,sp,64
"""

cave, L = assemble(CODE, cave_src)

def one(addr, line):
    w, _ = assemble(addr, line)
    return w[addr]

# (address, expected original word, new word)
hooks = [
    # set_row entry -> our remap hook
    (0x2d56f0, 0x27bdffc0, one(0x2d56f0, f"j {L['setrow']}")),
    (0x2d56f4, 0xffbf0030, 0),
    # set_row_stat: accept index 30
    (0x2d7104, 0x28a1001e, one(0x2d7104, "slti at,a1,31")),
    # set_row_stat: 1-8 scale only for 26..29 (so 30 shows as 1-99)
    (0x2d7118, 0x2861001b, one(0x2d7118, "addiu v0,v1,-26")),
    (0x2d711c, 0x1020005f, one(0x2d711c, "sltiu at,v0,4")),
    (0x2d7120, 0x00000000, one(0x2d7120, "bne at,zero,0x2d729c")),
    (0x2d7124, 0x2402001a, 0),
    (0x2d7128, 0x1062005c, 0),
    # set_row_stat: label lookups go through our hook
    (0x2d715c, 0x0c07c0f4, one(0x2d715c, f"jal {L['label']}")),
    (0x2d71f8, 0x0c07c0f4, one(0x2d71f8, f"jal {L['label']}")),
    # get_stat: out-of-range index goes to our code
    (0x2573fc, 0x10200077, one(0x2573fc, "beq at,zero,0x2575e8")),
    (0x2575e8, 0x00000000, one(0x2575e8, f"j {L['overall']}")),
    (0x2575ec, 0x00000000, 0),
    # Master League team select label: team name function goes through tnhook
    (0x220930, 0x08088250, one(0x220930, f"j {L['tnhook']}")),
    # team select: hovered team name gets the squad OVR
    (0x2d9918, 0x0c08824c, one(0x2d9918, f"jal {L['teamname']}")),
]

def seq(addr, src):
    w, _ = assemble(addr, src)
    return [w[a] for a in sorted(w)]

# Edit-screen code (only in memory while Edit Player is open): (address, original, new)
OVL_CHECK = (0xb6c758, 0xb7e4)   # low half of "lw a0,-18460(gp)", untouched by the patch
overlay = [
    (0xb6dc04, 0x2407001e, one(0xb6dc04, "addiu a3,zero,31")),      # list has 31 rows
    (0xb6dc34, 0x2a02001e, one(0xb6dc34, "slti v0,s0,31")),         # fill 31 rows
    (0xb6d3cc, 0x8c42ca30, one(0xb6d3cc, f"jal {L['mapidx']}")),    # cursor -> stat
    (0xb6d3d0, 0x2452ffff, 0),
    (0xb6d3fc, 0x2841001f, one(0xb6d3fc, "slti at,v0,32")),
    (0xb6d408, 0x2442ffff, one(0xb6d408, "addiu v0,v0,-2")),
    (0xb6d450, 0x2402001f, one(0xb6d450, "addiu v0,zero,32")),      # bottom item is now 32
]
wrap_new = seq(0xb6d470, """
  lw a0,-13776(v0)
  slti at,a0,33
  bne at,zero,0xb6d488
  nop
  addiu a0,a0,-33
  nop
""")
wrap_old = [0x8c42ca30, 0x04410004, 0x3044001f, 0x10800002, 0x00000000, 0x2484ffe0]
overlay += [(0xb6d470 + 4 * i, o, n) for i, (o, n) in enumerate(zip(wrap_old, wrap_new))]
help_new = seq(0xb6d4c8, """
  slti at,a0,2
  sll v1,a0,2
  lui v0,0xc6
  addiu v1,v1,-4
  movn v1,zero,at
  addu v0,v0,v1
  jal 0x1b4560
  lw a0,25584(v0)
""")
help_old = [0x0004183c, 0x3c0200c6, 0x0003183f, 0x244263f0, 0x00031880, 0x00431021, 0x0c06d158, 0x8c440000]
overlay += [(0xb6d4c8 + 4 * i, o, n) for i, (o, n) in enumerate(zip(help_old, help_new))]
overlay += [
    (0xb6d590, 0x24a3001f, one(0xb6d590, "addiu v1,a1,32")),        # up wraps over 33 slots
    (0xb6d5cc, 0x2841001f, one(0xb6d5cc, "slti at,v0,32")),         # down limit
    (0xb6d620, 0x2841001f, one(0xb6d620, "slti at,v0,32")),         # left/right range
    (0xb6c9bc, 0x2841001f, one(0xb6c9bc, "slti at,v0,32")),
    (0xb6c9c8, 0x2442ffff, one(0xb6c9c8, "addiu v0,v0,-2")),
    (0xb6daf4, 0x2aa1001f, one(0xb6daf4, "slti at,s5,32")),         # highlight range
    (0xc61784, 0x0000001f, 0x00000020),                             # bottom item cursor value
    (0xb6dc40, 0x8e620004, one(0xb6dc40, f"jal {L['fixlayout']}")), # fix Default position + panels
    (0xb6dc64, 0x24070020, one(0xb6dc64, "addiu a3,zero,33")),      # scroll bar: 33 slots
]

# Optimal Formation data: label text, position role -> playable-position category, kicker/captain offsets
oc_bytes = (b"Optimal Formation" + b"\x00" * 15
            + bytes([0, 2, 1, 1, 3, 3, 4, 5, 5, 6, 7, 7, 8, 9, 9, 10, 11]) + b"\x00" * 15
            + struct.pack("<8H", 2136, 2137, 2138, 2139, 2140, 2141, 2006, 2007))
oc_data = [(STR2 + i, struct.unpack_from("<I", oc_bytes, i)[0]) for i in range(0, len(oc_bytes), 4)]
assert CATTAB == STR2 + 32 and REFTAB == STR2 + 64
data = [(FLAG, 0)] + [(STR + i, w) for i, w in
        zip(range(0, 8, 4), struct.unpack("<2I", b"Overall\x00"))]

if __name__ == "__main__":
    dump = open(sys.argv[1], "rb").read()
    bad = [(hex(a), hex(word(dump, a)), hex(o)) for a, o, n in hooks if word(dump, a) != o]
    print("original mismatches:", bad)
    cave_free = all(word(dump, a) == 0 for a in range(FLAG, max(cave) + 4, 4))
    print("cave free:", cave_free, "cave end:", hex(max(cave) + 4))
    for a in sorted(cave):
        print("%08x: %08x  %s" % (a, cave[a], dis(cave[a], a)))
    print("--- hooks")
    for a, o, n in hooks:
        print("%08x: %08x -> %08x  %s" % (a, o, n, dis(n, a)))

def check_overlay(dump):
    bad = [(hex(a), hex(word(dump, a)), hex(o)) for a, o, n in overlay if word(dump, a) != o]
    print("overlay original mismatches:", bad)
    a, v = OVL_CHECK
    print("overlay check halfword:", hex(struct.unpack_from("<H", dump, a)[0]), "want", hex(v))
    print("--- overlay")
    for a, o, n in overlay:
        print("%08x: %08x -> %08x  %s" % (a, o, n, dis(n, a)))

# Team select screen code (cup/league "P 1 : Name" label): (address, original, new)
TS_CHECKS = [(0x8fef1c, 0xec58), (0x8fef48, 0xec60)]   # untouched halfwords of the format string addresses
teamsel = [(a, 0x0c08824c, one(a, f"jal {L['teamname']}")) for a in (0x8fef34, 0x8ff144, 0x8ff188)]

# Formation screen stats panel: (address, original, new), guarded by untouched halfwords
FM_CHECKS = [(0x88a378, 0x1ce0), (0x88c714, 0x1f3a)]
formation = [
    (0x88ee60, 0x0c2232ac, one(0x88ee60, f"jal {L['fmfill']}")),   # fill page entries through our code
    (0x88a370, 0x3c02008a, one(0x88a370, f"j {L['fmlabel']}")),    # name lookup knows "Overall"
    (0x88a374, 0x00041880, 0),
]
def _lists(old):
    b = bytearray(old)
    p7 = 0x8a1fd6 - 0x8a1fd4
    b[p7:p7 + 26] = bytes([0x03, 0xFE] + list(range(0x04, 0x1A)) + [0xFF, 0x00])
    p8 = 0x8a1ff0 - 0x8a1fd4
    b[p8:p8 + 11] = bytes([0x1A, 0x1B, 0x1C, 0x1D, 0x1E, 0x1F, 0x21, 0x20, 0x22, 0xFF, 0x00])
    return bytes(b)
LISTS_OLD = bytes.fromhex("0000030405060708090a0b0c0d0e0f101112131415161718191aff001b1c1d1e1f212022ff000000")
LISTS_NEW = _lists(LISTS_OLD)
formation += [(0x8a1fd4 + i, struct.unpack_from("<I", LISTS_OLD, i)[0], struct.unpack_from("<I", LISTS_NEW, i)[0])
              for i in range(0, len(LISTS_OLD), 4) if LISTS_OLD[i:i+4] != LISTS_NEW[i:i+4]]

