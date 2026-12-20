import json
S = json.load(open('survey_mapflags.json'))
COL = {'Hub1Item', 'Hub2Item', 'Hub3Item', 'Hub4Item', 'ChocolateFrog'}
for k in sorted(S):
    if not k.endswith('_1'): continue
    m = k[:-2]
    if m + '_0' not in S: continue
    on = {(x, z, s): f for f, s, x, z in S[k] if s in COL}
    off = {(x, z, s): f for f, s, x, z in S[m + '_0'] if s in COL}
    d = sorted((off.get(q), on.get(q), q[2]) for q in set(on) | set(off) if on.get(q) != off.get(q))
    full = [f for f, *_ in S[k]] != [f for f, *_ in S[m + '_0']]
    print(m, 'collectibles moved:', len(d), d[:4], '| any number moved:', full)
