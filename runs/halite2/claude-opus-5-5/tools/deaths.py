import json,sys,math
d=json.load(open(sys.argv[1])); fr=d['frames']; mv=d['moves']; P={p['id']:p for p in d['planets']}
for i,f in enumerate(fr):
  evs=f.get('events',[])
  pd=[e for e in evs if e['event']=='destroyed' and e['entity']['type']=='planet']
  for e in pd: print('PLANET DESTROYED frame',i,e['entity'])
  des=[e for e in evs if e['event']=='destroyed' and e['entity']['type']=='ship']
  for e in des:
    o=e['entity']['owner']; sid=e['entity']['id']
    for e2 in des:
      if e2 is e: continue
      if abs(e2['time']-e['time'])<1e-3 and math.hypot(e2['x']-e['x'],e2['y']-e['y'])<1.2 and e2['entity']['owner']==o and sid<e2['entity']['id']:
        for s in (sid,e2['entity']['id']):
          sh=fr[i]['ships'][str(o)][str(s)]; m=mv[i].get(str(o),[{}])[0].get(str(s))
          print('OWN frame',i,'t',e['time'],s,round(sh['x'],3),round(sh['y'],3),sh['docking']['status'],m)
    for p in P.values():
      if math.hypot(p['x']-e['x'],p['y']-e['y'])<p['r']+0.7 and not pd:
        sh=fr[i]['ships'][str(o)][str(sid)]; m=mv[i].get(str(o),[{}])[0].get(str(sid))
        print('PLANETHIT frame',i,'t',e['time'],sid,round(sh['x'],3),round(sh['y'],3),sh['docking']['status'],m,'planet',p['id'],p['r'], round(math.hypot(p['x']-sh['x'],p['y']-sh['y']),3))
