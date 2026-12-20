import pathlib,json,subprocess,concurrent.futures,time
R=pathlib.Path(__file__).resolve().parent
E='/home/andrew/.t3/projects/the-dragon-test/halite2/halite'
def run(c):
 n,w,h,seed,seat=c;d=R/'tests'/f'duel-{n}-{w}-{seed}-{seat}';d.mkdir(exist_ok=True)
 cmds=[str(R/('run.sh' if i==seat else 'run-v1.sh')) for i in range(n)]
 p=subprocess.run([E,'-q','--no-compression','--log','-s',str(seed),'-d',f'{w} {h}','-i','.',*cmds],cwd=d,text=True,capture_output=True,timeout=180)
 a=json.loads(p.stdout);(d/'result.json').write_text(p.stdout)
 row=dict(n=n,w=w,seed=seed,seat=seat,rank=a['stats'][str(seat)]['rank'],max_ms=max(v['max_frame_response_time'] for v in a['stats'].values()))
 print(row,flush=True);return row
cases=[(n,w,h,seed,seat) for n in (2,4) for w,h in ((240,160),(384,256)) for seed in (101,202,303,404,505,606,707,808) for seat in ((0,1) if n==2 else (0,))]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: rows=list(pool.map(run,cases))
(R/'compare_results.json').write_text(json.dumps(rows,indent=2))
for n in (2,4):
 for w in (240,384):
  a=[x for x in rows if x['n']==n and x['w']==w];print('SUMMARY',n,w,sum(x['rank']==1 for x in a),len(a),sum(x['rank'] for x in a)/len(a))
