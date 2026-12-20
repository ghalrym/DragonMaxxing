import subprocess,json,pathlib,concurrent.futures,time
ROOT=pathlib.Path(__file__).resolve().parent
ENGINE='/home/andrew/.t3/projects/the-dragon-test/halite2/halite'
def run(spec):
 n,size,seed,selfplay=spec
 name=f'{n}p-{size[0]}-{seed}-'+('self' if selfplay else 'starter')
 folder=ROOT/'tests'/name;folder.mkdir(exist_ok=True)
 bots=[str(ROOT/'run.sh')]*n if selfplay else [str(ROOT/'starter/run.sh')]*n
 seat=seed%n;bots[seat]=str(ROOT/'run.sh')
 t=time.time();res=subprocess.run([ENGINE,'-q','--no-compression','-s',str(seed),'-d',f'{size[0]} {size[1]}','-i',str(folder),*bots],cwd=folder,capture_output=True,text=True,timeout=240)
 (folder/'result.json').write_text(res.stdout)
 data=json.loads(res.stdout); replay=json.loads(pathlib.Path(data['replay']).read_text())
 row=dict(name=name,n=n,selfplay=selfplay,seat=seat,stats=data['stats'],errors=data['error_logs'],replay_frames=len(replay['frames']),seconds=time.time()-t)
 print(json.dumps(row),flush=True);return row
if __name__=='__main__':
 specs=[(n,size,seed,selfplay) for n in [2,4] for size in [(240,160),(384,256)] for selfplay in [False,True] for seed in ([101,102,103] if not selfplay else [104])]
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(run,specs))
 (ROOT/'tests/summary.json').write_text(json.dumps(rows,indent=2))
