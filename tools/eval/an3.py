import sys, random
L=open(sys.argv[1]).read().split('\n'); labs=L[0].split(); M=[list(map(int,l.split())) for l in L[1:] if l.strip()]
R=[i for i,l in enumerate(labs) if l=='r']; groups={}
for i,l in enumerate(labs):
    if l!='r': groups.setdefault(l,[]).append(i)
random.seed(1); fr=[]; fa={g:[] for g in groups}
for _ in range(500):
    E=random.sample(R,6); P=[i for i in R if i not in E]
    for p in P: fr.append(max(M[p][e] for e in E))
    for g,ix in groups.items():
        for p in ix: fa[g].append(max(M[p][e] for e in E))
for g in groups: print(f"{g}: max score vs enrolled = {max(fa[g])}   (per-probe max: {[max(M[p][e] for e in R) for p in groups[g]]})")
allfa=[s for v in fa.values() for s in v]
for t in [5,6,7,8,10,12]:
    print(f"T={t:2d}  FRR={sum(s<t for s in fr)/len(fr)*100:5.1f}%  FAR={sum(s>=t for s in allfa)/len(allfa)*100:5.1f}%")
print("genuine median", sorted(fr)[len(fr)//2])
