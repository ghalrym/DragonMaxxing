import test,concurrent.futures,json,pathlib,subprocess
R=test.ROOT
def run(spec):
 n,size,seed=spec
 folder=R/'tests'/f'control-{n}-{size[0]}-{seed}';folder.mkdir(exist_ok=True)
 seat=seed%n;bots=[str(R/'baseline/run.sh')]*n;bots[seat]=str(R/'baseline/run.sh')
 r=subprocess.run([test.ENGINE,'-q','--no-compression','-s',str(seed),'-d',f'{size[0]} {size[1]}','-i',str(folder),*bots],cwd=folder,capture_output=True,text=True,timeout=240)
 (folder/'result.json').write_text(r.stdout);d=json.loads(r.stdout)
 row=dict(n=n,size=size,seed=seed,seat=seat,stats=d['stats'],errors=d['error_logs']);print(json.dumps(row),flush=True);return row
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(run,[(n,size,seed) for n in [2,4] for size in [(240,160),(384,256)] for seed in range(110,118)]))
(R/'tests/control.json').write_text(json.dumps(rows,indent=2))
