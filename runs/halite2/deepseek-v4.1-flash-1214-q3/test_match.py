import subprocess, sys, json, time, os
HALITE='/home/andrew/.t3/projects/the-dragon-test/halite2/halite'
RUN=os.path.dirname(os.path.abspath(__file__))
MY=os.path.join(RUN,'run.sh')
STARTER='python3 /home/andrew/.t3/projects/the-dragon-test/halite2/kit/starter-kits/Python3/MyBot.py'
def run(players, dims, seed, timeout=120, replay=False):
    cmd=[HALITE,'-q','-d',dims,'-s',str(seed),'-i',RUN]
    if not replay: cmd.append('-r')
    cmd += players
    t0=time.time()
    p=subprocess.run(cmd,cwd=RUN,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=timeout)
    dt=time.time()-t0
    # parse JSON part
    out=p.stdout
    try:
        j=json.loads(out[out.index('{'):])
    except Exception as e:
        print("PARSE FAIL",e,out[-2000:])
        return None
    return j,dt
if __name__=='__main__':
    mode=sys.argv[1] if len(sys.argv)>1 else '2p'
    dims=sys.argv[2] if len(sys.argv)>2 else '240 160'
    seed=int(sys.argv[3]) if len(sys.argv)>3 else 1
    if mode=='2p':
        players=[MY,STARTER]
    elif mode=='4p':
        players=[MY,STARTER,STARTER,STARTER]
    elif mode=='self2':
        players=[MY,MY]
    elif mode=='self4':
        players=[MY,MY,MY,MY]
    res=run(players,dims,seed,replay=False)
    j,dt=res
    print('elapsed',round(dt,2))
    print(json.dumps(j,indent=2)[:3000])
