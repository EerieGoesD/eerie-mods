"""Rebuilds the [Optimal Squad] section and writes the full file and the single-mod file."""
import re, sys
import oc_build as o
from asm import assemble

cave, L = assemble(o.BASE, o.fill(o.source2()))
assert max(cave) + 4 <= 0xF2000
lab = assemble(0x887c68, 'jal %d' % L['oclabel'])[0][0x887c68]
inp = assemble(0x89d930, 'jal %d' % L['ocinput'])[0][0x89d930]
sec = ['[Optimal Squad]', 'author=EERIE',
       'description=Adds Optimal Squad to the formation screen menu, in place of Controls. It opens Optimal Ability (highest total Overall), Optimal Condition (players in the best form first), Both (Overall after form, as the match uses it) and a Keep Formation tickbox (only the players change, the formation stays). Only players who can play each position are used. Bug reports: eeriegoesd.com',
       '', '// Menu texts, position-to-category table, kicker and captain offsets, option list']
sec += ['patch=1,EE,%08X,word,%08X' % (a, w) for a, w in o.data()]
sec += ['', '// New code']
sec += ['patch=1,EE,%08X,word,%08X' % (a, cave[a]) for a in sorted(cave)]
sec += ['', '// Formation screen menu: Optimal Squad in place of Controls, only while it is loaded',
        'patch=1,EE,E0041CE0,extended,0088A378',
        'patch=1,EE,E0035580,extended,0089D9EC',
        'patch=1,EE,20887C68,extended,%08X // 0C07C0F4' % lab,
        'patch=1,EE,208A55A4,extended,%08X // 0089DCFC' % L['ochandler'],
        'patch=1,EE,2089D930,extended,%08X // 0C221F30' % inp]
sec = '\n'.join(sec)
full = open(sys.argv[1]).read()
a = full.index('[Optimal Squad]') if '[Optimal Squad]' in full else full.index('[Optimal Formation]'); b = full.index('[Real Names]')
full = full[:a] + sec + '\n\n' + full[b:]
open('SLES-53544_BFDF7C5A.pnach', 'w').write(full)
head = full.split('\n')[0]
import os
os.makedirs('out/OptimalSquad', exist_ok=True)
open('out/OptimalSquad/SLES-53544_BFDF7C5A.pnach', 'w').write(head + '\n\n' + sec + '\n')
print('section lines', sec.count('\n') + 1, 'full lines', full.count('\n'))
