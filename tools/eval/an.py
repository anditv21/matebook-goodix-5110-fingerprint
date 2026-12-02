import sys, random
M=[list(map(int,l.split())) for l in open(sys.argv[1])]
R=list(range(20)); O=list(range(20,26)); I=list(range(26,32))
random.seed(1); fr=[]; imp=[]; oo=[]
for _ in range(300):
    E=random.sample(R,6); P=[i for i in R if i not in E]
    for p in P: fr.append(max(M[p][e] for e in E))
    for p in I: imp.append(max(M[p][e] for e in E))
    for p in O: oo.append(max(M[p][e] for e in E))
for t in [5,6,7,8,10,12,15,20]:
    print(f"T={t:2d}  FRR={sum(s<t for s in fr)/len(fr)*100:5.1f}%  FAR(thumb/middle)={sum(s>=t for s in imp)/len(imp)*100:5.1f}%  'other'={sum(s>=t for s in oo)/len(oo)*100:5.1f}%")
print("impostor max", max(imp), "genuine median", sorted(fr)[len(fr)//2])
