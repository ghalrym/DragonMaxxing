import subprocess,time,json,pathlib
R=pathlib.Path(__file__).resolve().parent
rows=[]
for each in (100,500,1500):
    tokens=['2']
    for owner in (0,1):
        tokens.extend([str(owner),str(each)])
        for j in range(each):
            x=2+(j%60)*3+owner*192
            y=2+(j//60)*3
            tokens.extend(map(str,[owner*each+j,x,y,255,0,0,0,0,0,0]))
    tokens.append('0');line=' '.join(tokens)
    start=time.monotonic()
    p=subprocess.run([str(R/'run.sh')],input='0\n384 256\n'+line+'\n'+line+'\n',text=True,capture_output=True,cwd=R,timeout=3)
    elapsed=time.monotonic()-start
    lines=p.stdout.splitlines()
    assert p.returncode==0 and p.stderr=='' and len(lines)==2 and lines[0]=='Asterion'
    row={'ships_per_player':each,'elapsed_ms':round(elapsed*1000,2),'returncode':p.returncode}
    rows.append(row);print(row)
(R/'stress_results.json').write_text(json.dumps(rows,indent=2))
