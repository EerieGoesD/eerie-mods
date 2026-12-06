"""Optimal Formation patch: source, assembly and the published-file check."""
import re, struct
from asm import assemble

GET_STAT = 0x2573f0
STR2, CATTAB, REFTAB, OCB = 0xF00C0, 0xF00E0, 0xF0100, 0x90000
STR_AB, STR_CO, STR_BO, OCLIST = 0xF0120, 0xF0130, 0xF0144, 0xF0150
SUB, OCMODE, KEEP = 0xF01A0, 0xF01A4, 0xF01A8   # runtime only, never written by the patch
STR_K0, STR_K1 = 0xF0158, 0xF016C
RECBASE = 0x55dda5                     # form byte of the first match-player record (home side)
from oc_v2 import v2
from oc_v3 import v3, data
BASE = 0xF1540

def source():
    s = open('oc_src_orig.txt').read()
    old = """occok:
  jal 0x224480
  nop
  beq v0,zero,occnx
  daddu s6,v0,zero
  daddu a0,s6,zero
  jal GET_STAT
  addiu a1,zero,30
"""
    new = """occok:
  jal 0x224480
  nop
  beq v0,zero,occnx
  daddu s6,v0,zero
  jal ocovr
  daddu a0,s6,zero
"""
    assert s.count(old) == 1
    s = s.replace(old, new)
    s += """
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
  jal GET_STAT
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
    return s

def source2():
    return v3(v2(source()))

def fill(s):
    for n, v in (('GET_STAT', GET_STAT), ('STR2', STR2), ('CATTAB', CATTAB), ('REFTAB', REFTAB), ('OCB', OCB),
                 ('STR_AB', STR_AB), ('STR_CO', STR_CO), ('STR_BO', STR_BO), ('OCLIST', OCLIST),
                 ('SUB', SUB), ('OCMODE', OCMODE), ('RECBASE', RECBASE), ('KEEP', KEEP),
                 ('STR_K0', STR_K0), ('STR_K1', STR_K1)):
        s = re.sub(r'\b%s\b' % n, str(v), s)
    return s

if __name__ == '__main__':
    cave, L = assemble(BASE, fill(source()))
    pub = {}
    for l in open('/Users/eeriegoesd/Documents/GitHub/eerie-mods/pes5/OptimalFormation/SLES-53544_BFDF7C5A.pnach'):
        m = re.match(r'patch=1,EE,000F(1[0-9A-F]{3}),word,([0-9A-F]{8})', l)
        if m: pub[0xF0000 + int(m.group(1), 16)] = int(m.group(2), 16)
    print('words', len(cave), len(pub), 'match', cave == pub)
    print({k: hex(v) for k, v in L.items() if k in ('ochandler', 'oclabel', 'ocmain', 'ocgen', 'ocdp', 'ocovr')})
