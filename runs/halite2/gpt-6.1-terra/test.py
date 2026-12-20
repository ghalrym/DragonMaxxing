import subprocess,json
engine='/home/andrew/.t3/projects/the-dragon-test/halite2/halite'
for size in ['240 160','384 256']:
 for mode,bots in [('mixed2',['./run.sh','./starter.sh']),('self2',['./run.sh']*2),('mixed4',['./run.sh']+['./starter.sh']*3),('self4',['./run.sh']*4)]:
  for seed in [11,23,37]:
   p=subprocess.run([engine,'-q','-d',size,'-s',str(seed)]+bots,capture_output=True,text=True,timeout=120)
   try:
    data=json.loads(p.stdout); stats=data['stats']; print(size,mode,seed,'rank',stats['0']['rank'],'max_ms',max(x['max_frame_response_time'] for x in stats.values()),'errors',data.get('error_logs'), 'replay',data.get('replay'),flush=True)
   except Exception: print('FAIL',p.returncode,p.stdout[:300],p.stderr[:300],flush=True)
