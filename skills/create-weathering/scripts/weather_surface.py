"""Deterministic material fields on a measured street. Only NumPy is required."""
import heapq
import math

import numpy as np

from weather_plan import rng, reserves, need, sign

F=np.float32
def sat(a):
    return np.clip(a,0,1)


def smooth(a,b,x):
    t=sat((x-a)/(b-a))
    return t*t*(3-2*t)


def bell(x):
    return np.exp(-x*x)


def resize(arr,rows,cols):
    """Bilinear sampling with matching endpoints for collision and texture grids."""
    if arr.shape==(rows,cols):
        return arr
    h,w=arr.shape
    x=np.linspace(0,w-1,cols,dtype=F)
    y=np.linspace(0,h-1,rows,dtype=F)
    i,j=np.minimum(x.astype(int),w-2),np.minimum(y.astype(int),h-2)
    a,b=(x-i).astype(F),(y-j).astype(F)[:,None]
    line=arr[:,i]*(1-a)+arr[:,i+1]*a
    return np.ascontiguousarray(line[j]*(1-b)+line[j+1]*b,dtype=F)


class Grid:
    def __init__(self,d,ppm):
        self.length,self.width=d["length_m"],d["width_m"]
        self.rows=round(self.width*ppm)+1
        self.cols=round(self.length*ppm)+1
        self.x=np.linspace(0,self.length,self.cols,dtype=F)[None,:]
        self.y=np.linspace(self.width/2,-self.width/2,self.rows,dtype=F)[:,None]
        self.pitch=(self.length/(self.cols-1),self.width/(self.rows-1))
        self.seed=d["seed"]

    def empty(self):
        return np.zeros((self.rows,self.cols),dtype=F)

    def noise(self,tag,cell):
        # Smoothstep interpolation of a metre-aligned lattice. The phase is stable
        # across output resolutions. No Python process hash or wall clock is used.
        gen=np.random.default_rng(rng(self.seed,tag,cell).getrandbits(64))
        u,v=self.x.ravel()/cell,(self.width/2-self.y.ravel())/cell
        i,j=u.astype(int),v.astype(int)
        table=gen.random((int(j.max())+2,int(i.max())+2),dtype=F)
        a,b=smooth(0,1,(u-i).astype(F)),smooth(0,1,(v-j).astype(F))[:,None]
        line=table[:,i]*(1-a)+table[:,i+1]*a
        return np.ascontiguousarray((line[j]*(1-b)+line[j+1]*b)*2-1,dtype=F)

    def at(self,a,x,y):
        dx,dy=self.pitch
        u=min(self.cols-1,max(0,x/dx))
        v=min(self.rows-1,max(0,(self.width/2-y)/dy))
        i,j=min(int(u),self.cols-2),min(int(v),self.rows-2)
        l,t=u-i,v-j
        return float((1-t)*((1-l)*a[j,i]+l*a[j,i+1])+t*((1-l)*a[j+1,i]+l*a[j+1,i+1]))

    def window(self,x,y,r):
        dx,dy=self.pitch
        u,v=x/dx,(self.width/2-y)/dy
        ys=slice(max(0,int(v-r/dy)),min(self.rows,math.ceil(v+r/dy)+1))
        xs=slice(max(0,int(u-r/dx)),min(self.cols,math.ceil(u+r/dx)+1))
        return (ys,xs), self.x[:,xs]-x,self.y[ys,:]-y


def allowed(g,d,mode="surface"):
    """A soft transition outside each protected area, zero inside it."""
    mask=g.empty()+1
    if mode=="spill":
        boxes=reserves(d)
    elif mode=="supports":
        boxes=d.get("occupied",[])
    else:
        boxes=d["protected"]
    for a,b,c,e in boxes:
        dx,dy=g.pitch
        r=.25 if mode=="supports" else .15
        xs=slice(max(0,int((a-r)/dx)),min(g.cols,math.ceil((b+r)/dx)+1))
        ys=slice(max(0,int((g.width/2-e-r)/dy)),min(g.rows,math.ceil((g.width/2-c+r)/dy)+1))
        x,y=g.x[:,xs],g.y[ys,:]
        dist=np.maximum(np.maximum(a-x,x-b),np.maximum(c-y,y-e))
        np.minimum(mask[ys,xs],smooth(.015,r,dist),out=mask[ys,xs])
    return mask


def basins(z,outlets):
    """Priority flood from open road ends and drain lips. Kerbs hold water in."""
    h,w=z.shape
    seen=np.zeros(z.shape,bool)
    spill=z.copy()
    heap=[]
    def push(y,x,level):
        seen[y,x]=True
        spill[y,x]=level
        heapq.heappush(heap,(float(level),y,x))
    for y in range(h):
        push(y,0,z[y,0])
        push(y,w-1,z[y,-1])
    for y,x,lip in outlets:
        if 0<x<w-1 and not seen[y,x]:
            push(y,x,max(float(z[y,x]),float(lip)))
    while heap:
        height,i,j=heapq.heappop(heap)
        for a,b in ((i-1,j),(i,j-1),(i+1,j),(i,j+1)):
            if a<0 or b<0 or a>=h or b>=w or seen[a,b]:
                continue
            push(a,b,max(height,z[a,b]))
    return spill


def ruts(g,d):
    wave=.124*g.noise("team",4.0)+.081*np.sin(g.x*.78+.7)+.012*g.noise("veer",.19)
    gauge=min(.73,d["clear_m"]*.285)
    r=np.abs(np.abs(g.y-wave)-gauge)
    second=np.abs(np.abs(g.y+.18+.09*np.sin(g.x*.45))-gauge*.96)
    return sat(d["carts"]*(bell(r/.078)+.32*bell(second/.062))), r


def relief(p,g):
    d=p["street"]
    gate=allowed(g,d)
    x,y=g.x,g.y
    run=x*(d["slope_pct"]*.01)
    edge=np.abs(y)/(d["width_m"]/2)
    crown=-d["crown_cm"]*.01*edge**1.7
    track,dist=ruts(g,d)
    gutter=bell((np.abs(y)-p["gutter_y_m"])/.165)
    factor={"setts":.23,"mixed":.83,"earth":1.0}[d["surface"]]
    abrasion=(1-.68*d["upkeep"])
    hollow=(.019*g.noise("earth",1.12)+.010*g.noise("earth",.43)+.003*g.noise("earth",.16))*abrasion
    ridge=.005*bell((dist-.118)/.042)*d["carts"]
    # Crossfall and open drainage are civil geometry. Wear fades before thresholds.
    z=run+crown+gate*(hollow+factor*(ridge-.027*track)-gutter*(.030+.011*g.noise("erode",1.38))*(d.get("gutter_depth_cm",3.)/3.))
    outlets=[]
    for drain in p["drains"]:
        dx,dy=g.pitch
        v=round((d["width_m"]/2-drain["y"])/dy)
        u=round(drain["x"]/dx)
        z-=gate*.011*bell((x-drain["x"])/.57)*bell((y-drain["y"])/.25)
        if drain["flow"]>0:
            outlets.append((v,u,z[v,u]+.05*(1-drain["flow"])**1.8))
    if d.get("occupied"):
        # Flatten local wear below carried geometry without erasing the street
        # grade, which would otherwise dig pits along a sloped support edge.
        z=run+(z-run)*allowed(g,d,"supports")
    z=z.astype(F)
    return z,basins(z,outlets)


def rain(d,state):
    """Effective rain and drying. Artistic snapshots, not a fluid solver."""
    if state=="dry" or not d["rain_mm"]:
        return 0.,0.
    t=0 if state=="rain" else d["drying_hours"]
    evaporation={"winter":.6,"autumn":1.,"spring":1.2,"summer":2.2}[d["season"]]
    return min(1,d["rain_mm"]/14)*math.exp(-t*evaporation/5.8), max(0.,d["rain_mm"]-t*evaporation*2.55)


def standing_water(p,g,z,spill,state):
    d=p["street"]
    damp,mm=rain(d,state)
    if mm<=0:
        return g.empty()
    # Lower every basin's spill surface together as the rain recedes. Maximum
    # retained depth is tied to rainfall. Flow attenuates residual drain pools.
    deficit=.026*math.exp(-mm/7.)
    depth=np.minimum(np.maximum(0,spill-deficit-z),mm*.0014)
    for dr in p["drains"]:
        close=bell((g.x-dr["x"])/.6)*bell((g.y-dr["y"])/.29)
        depth*=1-close*dr["flow"]
    return depth * allowed(g,d)


def stamp(g,a,x,y,yaw,amount,hoof):
    view,dx,dy=g.window(x,y,.19)
    c,s=math.cos(yaw),math.sin(yaw)
    u=dx*c+dy*s
    v=dy*c-dx*s
    if hoof:
        q=np.sqrt((u/.072)**2+(v/.059)**2)
        hit=bell((q-.80)/.18)*smooth(-.058,-.031,u)+.24*bell(q)
    else:
        toe=((u-.047)/.077)**2+((v+.004)/.051)**2
        heel=((u+.090)/.039)**4+(v/.035)**4
        hit=np.maximum(smooth(1.2,.62,toe),smooth(1.2,.62,heel))
        hit=np.maximum(hit,.38*bell((v-.016)/.021)*bell((u+.028)/.045))
    np.maximum(a[view],hit*amount,out=a[view])


def tracks(g,d):
    sole,hoof=g.empty(),g.empty()
    w=g.width
    for t in range(math.ceil(d["feet"]*min(9,w*1.4))):
        random=rng(d["seed"],"walker",t)
        x=random.uniform(.12,1.3)
        y=random.uniform(-w*.35,w*.35)
        step=random.uniform(.49,.72)
        side=1
        direction=math.pi if random.random()<.5 else 0
        while x<g.length:
            stamp(g,sole,x,y+side*.092,direction+random.uniform(-.19,.19),
                  random.uniform(.43,1)*min(1,d["feet"]*2),False)
            x+=step*random.uniform(.9,1.1)
            side*=-1
            y=max(-w*.42,min(w*.42,y+random.uniform(-.073,.073)))
    if d["horses"]:
        random=rng(d["seed"],"hooves")
        x=.33
        while x<g.length:
            for i,(s,k) in enumerate(((1,0),(-1,.44),(1,.13),(-1,.60))):
                stamp(g,hoof,x+k,.13*math.sin(x*.5)+s*.16+random.uniform(-.027,.027),
                      random.uniform(-.21,.21),random.uniform(.60,1.)*d["horses"],True)
            x+=random.uniform(.93,1.34)
    return sole,hoof


def paving(g,d):
    """Rounded, staggered stones, worn edges, fractured faces and varied joints."""
    distort=g.noise("warp",.29)*.014+g.noise("chip",.058)*.006
    xx=g.x+distort+.02*g.noise("course",.33)
    yy=g.y+.022*g.noise("warp-y",.37)+.006*g.noise("chip-y",.054)+.038*g.noise("patch-y",1.19)
    scale=.255
    row=np.floor((yy+scale*.45)/scale)
    v=(yy+scale*.45)/scale-row
    xx=xx+.026*g.noise("bow",.85)
    xx=xx/.38+row*.491+.104*np.sin(row*5.18)
    col=np.floor(xx)
    u=xx-col
    def hashed(i,j):
        a=(i.astype(np.int64)*75331+j.astype(np.int64)*28657+(d["seed"]%80021))%104729
        return ((a*a*5449)%65521).astype(F)/32760.-1.
    stone=hashed(row,col)
    # Neighbouring blocks share their displaced boundary.
    left=.084*stone
    right=1+.084*hashed(row,col+1)
    u=np.where(u<left,u+1,u)
    u=np.where(u>right,u-1,u)
    changed=(u<0)|(u>1)
    if changed.any():
        col=col+np.where(u<0,1,np.where(u>1,-1,0))
        stone=hashed(row,col)
        left=.084*stone
        right=1+.084*hashed(row,col+1)
    margin=np.minimum((u-left)*.38,(right-u)*.38)
    band=np.minimum(v,1-v)*scale
    # Rounded corners soften thin rows, with chips where the surface has broken.
    gap=np.minimum(margin,band)-.011*bell((margin-band)/.017)*bell(np.minimum(margin,band)/.036)
    face=smooth(.002,.022,gap+g.noise("edge",.035)*.006)
    fracture=np.abs(g.noise("vein",.17)+.22*g.noise("vein",.046))
    crack=(1-smooth(.017,.079,fracture))*smooth(.21,.78,g.noise("broken",.45))*.92
    return face,stone,crack


def runoff(g,p):
    """Slope-directed, narrowing streaks from individual shops to their own gutter."""
    d=p["street"]
    out=[]
    for i,s in enumerate(p["spills"]):
        k=sign(s["side"])
        travel=max(.1,p["gutter_y_m"]-abs(s["y"]))
        r=s["radius_m"]
        # Only allocate the neighbourhood of this source.
        view,dx,dy=g.window(s["x"],s["y"],travel+2*r+1.2)
        t=dy*k/travel
        j=rng(d["seed"],s["source"],"drip")
        side=j.uniform(-.13,.13)
        path=-min(1,max(-1,d["slope_pct"]*.45))*t+.053*np.sin(t*8+i)+side*t
        trail=bell((dx-path)/(.055+.08*sat(t)))*smooth(-.11,.06,t)*smooth(1.12,.88,t)
        spill=bell(dx/(r*1.04))*bell(dy/(r*.69))
        for _ in range(15):
            rad=j.uniform(.016,.072)
            spill+=j.uniform(.17,.68)*bell((dx-j.gauss(0,.83*r))/rad)*bell((dy-j.gauss(0,.77*r))/rad)
        if s["kind"] not in ("blood","effluent","dye","grease","clay"):
            trail=trail*0
        out.append((view,s,spill,trail))
    return out
