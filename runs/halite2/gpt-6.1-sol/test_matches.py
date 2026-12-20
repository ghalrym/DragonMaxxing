#!/usr/bin/env python3
import concurrent.futures, json, pathlib, subprocess, time
ROOT=pathlib.Path(__file__).resolve().parent
ENGINE='/home/andrew/.t3/projects/the-dragon-test/halite2/halite'

def match(case):
    kind,n,w,h,seed,seat=case
    folder=ROOT/'tests'/f'{kind}-{n}p-{w}-{seed}-seat{seat}'
    folder.mkdir(parents=True,exist_ok=True)
    cmds=[str(ROOT/('run.sh' if kind=='self' or i==seat else 'starter.sh')) for i in range(n)]
    start=time.monotonic()
    proc=subprocess.run([ENGINE,'-q','--no-compression','--log','-s',str(seed),'-d',f'{w} {h}','-i','.',*cmds],cwd=folder,capture_output=True,text=True,timeout=180)
    (folder/'engine.stdout').write_text(proc.stdout)
    (folder/'engine.stderr').write_text(proc.stderr)
    data=json.loads(proc.stdout)
    replay=json.loads((folder/data['replay']).read_text())
    errors=[]; times=[]
    for f in set(data['error_logs'].values()):
        for p in json.loads((folder/f).read_text()):
            if p.get('Error'): errors.append(p['Error'])
            if kind=='self' or p['PlayerID']==seat:
                times.extend(frame['Time'] for frame in p['Frames'] if 'Time' in frame and frame.get('Turn',1)>0)
    row=dict(kind=kind,players=n,width=w,height=h,seed=seed,seat=seat,rank=data['stats'][str(seat)]['rank'],errors=errors,frames=replay['num_frames'],seconds=round(time.monotonic()-start,3),max_ms=max(times,default=0),mean_ms=sum(times)/max(1,len(times)),stats=data['stats'],replay=str(folder/data['replay']))
    print(json.dumps({k:v for k,v in row.items() if k not in ('stats','replay')}),flush=True)
    return row

if __name__=='__main__':
    cases=[]
    for n in (2,4):
      for w,h in ((240,160),(384,256)):
        for seed in (111,222,333,444,555,666):cases.append(('starter',n,w,h,seed,seed%n))
        for seed in (777,888):cases.append(('self',n,w,h,seed,seed%n))
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(match,cases))
    (ROOT/'test_results.json').write_text(json.dumps(rows,indent=2))
    for n in (2,4):
        r=[x for x in rows if x['kind']=='starter' and x['players']==n]
        print(f'{n}P STARTER WINS {sum(x["rank"]==1 for x in r)}/{len(r)}')
    print('ERRORS',sum(len(x['errors']) for x in rows),'MAX_MS',max(x['max_ms'] for x in rows))
