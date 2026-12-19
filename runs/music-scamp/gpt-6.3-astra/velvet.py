"""Velvet Getaway — a miniature caper in D minor."""
from pathlib import Path
from scamp import Session, wait, Envelope, Moment
from render_scamp import render_performance

root = Path(__file__).resolve().parent
s = Session(tempo=116)
s.fast_forward_to_beat(1000)
patches = dict(Smoke=59, Glass=11, Rhodes=4, Bass=32, Drums=(128,0), Strings=45)
parts = {name:s.new_silent_part(name) for name in patches}
score = {name:[] for name in parts}
def put(name,t,p,v,d):
    score[name].append((t,p,v,d))

# Root, fifth, approach tone, rootless keyboard voicing
changes = [
 (38,45,37,[53,60,64,69]),(36,43,35,[52,58,62,67]),
 (34,41,32,[53,57,60,64]),(33,40,37,[55,58,61,65]),
 (38,45,40,[53,60,64,69]),(41,48,35,[51,57,62,67]),
 (34,41,32,[53,57,60,64]),(33,40,44,[55,58,61,65]),
 (43,38,37,[53,58,62,69]),(36,43,35,[52,58,62,69]),
 (34,41,32,[53,57,60,64]),(38,45,38,[53,59,64,69])]
for i,(r,f,a,c) in enumerate(changes):
    t=4*i
    last=i==11
    for x,n,v,d in ([(0,38,.94,2.6)] if last else
        [(0,r,.88,.77),(.78,r+12,.54,.17),(1.52,f,.73,.38),(2.5,r+12,.8,.42),(3.28,a,.66,.57)]):
        if i==10 and x>=2: n=33 if x==2.5 else 37
        put('Bass',t+x,n,v,d)
    for x,v,d in ([(0,.72,2.8)] if last else
        ([(0,.61,.63),(1.52,.55,.32),(2.78,.49,.65)] if i%2==0 else
         [(.53,.56,.37),(1.78,.48,.54),(3,.64,.38)])):
        chord=[55,58,61,65] if i==10 and x>2 else c
        for j,n in enumerate(chord):
            put('Rhodes',t+x+.009*j,n,v-.035*(3-j),d)
    if last:
        put('Drums',t,49,.49,.8)
        put('Drums',t,36,.87,.25)
        break
    for k in range(8):
        if i in (3,7,10) and k>=6: continue
        put('Drums',t+k*.5+.025*(k%2),46 if k==5 else 42,
            [.46,.29,.39,.33,.47,.31,.4,.29][k],.17)
    for x,v in [(0,.85),(1.52,.64),(2.5,.76)]:
        put('Drums',t+x,36,v,.18)
    for x in (1,3):
        if x==3 and i in (3,7,10): continue
        put('Drums',t+x+.018,37 if i<8 else 38,.67,.15)
    if i in (3,7,10):
        for k,n in enumerate([38,50,47,45]):
            put('Drums',t+3+k*.25,n,.41+.09*k,.12)
    if 4<=i<=10:
        for k,x in enumerate([.76,1.51,2.51,3.26]):
            put('Strings',t+x,c[(k+i)%4]+12,.56+.08*(k%2),.17)

# The horn leaves the ends of phrases open for the vibes.
def horn(bar,notes):
    for x,n,d,v in notes:
        pitch=n
        if d>=.8:
            pitch=Envelope.from_levels_and_durations(
                [n-.34,n,n,n+.055,n-.05,n+.035,n-.13],
                [.09,d-.55,.09,.09,.09,.19])
            v=[v*.72,v,v*.92,v*.53]
        put('Smoke',bar*4+x,pitch,v,d)
horn(0,[(.5,69,.2,.63),(.78,72,.19,.69),(1,74,.42,.76),(1.53,77,.85,.78),(2.55,76,.2,.64),(3,72,.68,.67)])
horn(1,[(.02,70,.18,.62),(.52,67,1.05,.71)])
horn(2,[(.5,65,.21,.6),(.78,69,.16,.67),(1,72,.4,.72),(1.52,76,.89,.8),(2.55,74,.22,.68),(3,69,.62,.63)])
horn(3,[(0,70,.38,.72),(.54,69,.26,.57),(1,67,.38,.65),(1.52,61,1.22,.72)])
horn(4,[(0,62,.83,.71),(.99,69,.26,.68),(1.52,72,.22,.69),(1.78,74,.17,.74),(2,77,.41,.8),(2.53,81,1.18,.83)])
horn(5,[(.03,79,.4,.69),(.55,75,.88,.76),(1.54,72,.27,.64)])
horn(6,[(.52,74,.36,.69),(1,77,.36,.73),(1.52,81,.89,.79),(2.53,79,.22,.64),(3,76,.67,.7)])
horn(7,[(0,77,.39,.72),(.5,76,.24,.68),(1,73,.38,.72),(1.52,70,.84,.69),(2.53,69,.29,.57)])
horn(8,[(0,67,.4,.65),(.53,70,.23,.67),(.8,74,.16,.71),(1,77,1.33,.81),(2.52,76,.33,.67),(3,74,.67,.73)])
horn(9,[(0,72,.4,.62),(.53,74,.28,.67),(1,76,.42,.72),(1.53,79,1.13,.8),(3,82,.58,.78)])
horn(10,[(0,81,.83,.78),(1,77,.4,.7),(1.52,76,.32,.69),(2,73,.41,.75),(2.52,70,.3,.67),(3,69,.28,.64),(3.5,61,.28,.68)])
horn(11,[(0,62,2.27,.76)])
for t,notes in [(5.78,[79,82,86,88,86,82]),(14.75,[76,77,76,73,69]),
                (21.78,[79,81,84,87,86,81]),(30.75,[73,76,79,82,81]),
                (44,[74,81,83,88,89,93])]:
    for j,n in enumerate(notes):
        put('Glass',t+j*.25,n,.63+.06*(j%3),.45 if j<len(notes)-1 else 1.18)
def play(name):
    now=0
    for t,p,v,d in sorted(score[name],key=lambda event:event[0]):
        if t>now: wait(t-now)
        parts[name].play_note(p,v,d,blocking=False)
        now=t
    wait(48-now)
s.start_transcribing()
for name in parts: s.fork(play,args=(name,))
s.set_tempo_target(121,Moment.after_beats(32))
wait(40)
s.set_tempo_target(99,Moment.after_beats(4))
s.wait_for_children_to_finish()
perf=s.stop_transcribing()
render_performance(perf,str(root/'velvet.mp3'),midi_path=str(root/'velvet.mid'),
    presets=patches,pan=dict(Smoke=-.09,Glass=.43,Rhodes=-.36,Strings=.24,Drums=.03),
    gain_db=dict(Smoke=-3,Glass=1,Bass=3,Rhodes=-1,Strings=-2,Drums=-2))
