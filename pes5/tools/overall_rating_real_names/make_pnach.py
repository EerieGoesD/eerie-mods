"""Writes SLES-53544_BFDF7C5A.pnach: Widescreen + Overall Rating (as released), Optimal Formation, Real Names.
Also writes one file per mod into out/<Mod>/ (gametitle + that section only)."""
import os, re, build
from asm import assemble

base = open('pnach_before_oc.bak').read().rstrip('\n')
head, overall = base[:base.index('[Overall Rating]')], base[base.index('[Overall Rating]'):]

of = ['[Optimal Formation]', 'author=EERIE',
      'description=Adds Optimal Formation to the formation screen menu, in place of Controls. It picks the formation and starting eleven with the highest total Overall, using only players who can play each position. Bug reports: eeriegoesd.com',
      '', '// "Optimal Formation" label text, position-to-category table, kicker and captain offsets']
of += ['patch=1,EE,%08X,word,%08X' % (a, w) for a, w in build.oc_data]
of += ['', '// New code']
of += ['patch=1,EE,%08X,word,%08X' % (a, build.cave[a]) for a in sorted(build.cave) if a >= build.L['ochandler']]
lab = assemble(0x887c68, 'jal %d' % build.L['oclabel'])[0][0x887c68]
of += ['', '// Formation screen menu: Optimal Formation in place of Controls, only while it is loaded',
       'patch=1,EE,E0031CE0,extended,0088A378',
       'patch=1,EE,E0025580,extended,0089D9EC',
       'patch=1,EE,20887C68,extended,%08X // 0C07C0F4' % lab,
       'patch=1,EE,208A55A4,extended,%08X // 0089DCFC' % build.L['ochandler']]
of = '\n'.join(of)

rn = ('[Real Names]\nauthor=EERIE\ndescription=Renames the fake clubs, players, stadiums and competitions to their real names. '
      'A name you edit yourself is left alone. Bug reports: eeriegoesd.com\n\n' + open('names/section.txt').read().rstrip('\n'))


def check(sec):
    L = sec.split('\n'); i = 0
    while i < len(L):
        m = re.match(r'patch=1,EE,E0([0-9A-F]{2})[0-9A-F]{4},extended,0[0-9A-F]{7}$', L[i])
        if m:
            k = int(m.group(1), 16)
            assert i + k < len(L) and all(l.startswith('patch=1,EE,') for l in L[i+1:i+1+k]), L[i]
        i += 1


for s in (overall, of, rn):
    check(s)
full = head + overall + '\n\n' + of + '\n\n' + rn + '\n'
open('SLES-53544_BFDF7C5A.pnach', 'w').write(full)
gt = head.split('\n')[0] + '\n\n'
for name, sec in (('OptimalFormation', of), ('RealNames', rn)):
    os.makedirs('out/' + name, exist_ok=True)
    open('out/%s/SLES-53544_BFDF7C5A.pnach' % name, 'w').write(gt + sec + '\n')
print('full lines', full.count('\n'), [l for l in full.split('\n') if l.startswith('[')])
