import sys,os,math
from pathlib import Path
src=Path(__file__).resolve().parent
os.environ['XDG_CONFIG_HOME']=str(src/'.build/config')
os.environ['XDG_CACHE_HOME']=str(src/'.build/cache')
sys.path.insert(0,str(src))
import razem,numpy as np
g=razem.NetGame(False)
for k in range(8):
    g.key('6')
    g.key(str(k+1))
    assert g.stage=="planets" and g.planet==k
    g.key("Escape")
for hz in (30,60,144):
    dt=1/hz
    def advance(keys,seconds):
        g.held=set(keys)
        for i in range(round(hz*seconds)):g.update(dt)
    for yaw in (0,math.pi/2,math.pi,-math.pi/2):
        g.set_stage("walk")
        g.yaw=yaw
        p=g.pos.copy()
        advance("w",.4)
        assert np.dot(g.pos-p,[-math.sin(yaw),0,-math.cos(yaw)])>.9
        assert np.dot([math.sin(g.heading),0,math.cos(g.heading)],g.pos-p)>.9
        q=g.pos.copy()
        advance("",.35)
        assert np.linalg.norm(g.pos-q)<.17
    g.set_stage("walk")
    advance("w",3.)
    g.key("e")
    assert g.stage=="drive"
    advance("w",1.)
    advance("wd",.5)
    assert g.van[0]>-5.8 and g.steer<0
    advance(" ",1)
    assert g.brake and g.van_v==0
    before=g.van.copy()
    advance("s",.6)
    assert g.van_v<0 and g.van[2]>before[2]
    g.set_stage("walk")
    g.set_stage("drive")
    advance("wa",1.)
    assert g.van[0]<-6 and g.steer>0
    g.set_stage("walk")
    g.set_stage("drive")
    g.held={"w"}
    for i in range(25*hz):
        g.update(dt)
        if g.stage=="walkpad":break
    assert g.stage=="walkpad" and g.can_walk(g.pos)
    print(hz, "Hz, dojazd",round(i/hz,2),"s")
g.to_menu()
g.key('ArrowDown')
g.key('Enter')
assert g.stage=='cockpit'
for k in '12345':g.key(k)
assert g.stage=='ascent'
print("OK")
