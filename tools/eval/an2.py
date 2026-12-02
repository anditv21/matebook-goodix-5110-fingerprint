import sys, random
L=[list(map(int,l.split())) for l in open(sys.argv[1])]
G=L[0:20]; IMP=L[20:80]   # 60 synthetic impostor probes (mirror x, mirror y, rot180)
random.seed(1); fr=[]; fa=[]
for _ in range(300):
    E=random.sample(range(20),6); P=[i for i in range(20) if i not in E]
    for p in P: fr.append(max(G[p][e] for e in E))
    for p in range(60):
        k=p%20
        fa.append(max(IMP[p][e] for e in E if e!=k) if any(e!=k for e in E) else 0)
for t in [7,8,10,12,15,20]:
    print(f"T={t:2d}  FRR={sum(s<t for s in fr)/len(fr)*100:5.1f}%  FAR(synthetic)={sum(s>=t for s in fa)/len(fa)*100:6.2f}%")
print("synthetic impostor max", max(fa), " genuine median", sorted(fr)[len(fr)//2])
