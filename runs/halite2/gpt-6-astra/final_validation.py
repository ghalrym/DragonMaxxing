import test,concurrent.futures,json
specs=[(n,size,seed,selfplay) for n in [2,4] for size in [(240,160),(384,256)] for selfplay in [False,True] for seed in range(201,207)]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(test.run,specs))
(test.ROOT/'tests/final-validation.json').write_text(json.dumps(rows,indent=2))
