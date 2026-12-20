import json,sys
d=json.load(open(sys.argv[1])); fr=d['frames']; P={p['id']:p for p in d['planets']}
step=int(sys.argv[2]) if len(sys.argv)>2 else 10
print('planets',len(P),'total spots',sum(p['docking_spots'] for p in P.values()))
for i in range(0,len(fr),step):
  f=fr[i]; row=[]
  for o in range(d['num_players']):
    sh=f['ships'].get(str(o),{})
    dk=sum(1 for s in sh.values() if s['docking']['status']!='undocked')
    pl=[pid for pid,p in f['planets'].items() if p['owner']==o]
    spots=sum(P[int(pid)]['docking_spots'] for pid in pl)
    row.append(f"p{o}: ships={len(sh):3d} docked={dk:3d} planets={len(pl):2d} spots={spots:3d}")
  free=sum(P[int(pid)]['docking_spots'] for pid,p in f['planets'].items() if p['owner'] is None)
  print(f"{i:4d} free={free:3d} | "+" | ".join(row))
