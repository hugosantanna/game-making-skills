"""Geometry inserted in the staged copy of the Regia civic portico kit."""
from math import acos, cos, pi, sin


def _civic_ring(p,n,bay,height,r,peak):
    """Give every internal springing one owner and one through bearing."""
    half=bay*.5
    ledge=height+.048*1.843*r
    radius=half-.087
    centers=[(j+.5)*bay-.5*n*bay for j in range(n)]

    def intrados(j,a,rad):
        # A short flare spreads the foot on the measured capital. Ease back
        # into the original circular opening above the first three courses.
        s=1 if a<pi*.5 else -1
        z=rad*sin(a)
        joined=j+(1 if s==1 else -1) in range(n)
        t=max(0.,1.-z/.84) if joined else 0.
        f=t*t*(3.-2.*t)
        x=centers[j]+rad*cos(a)-s*.092*f
        return x,height+z+(ledge-height)*f

    def section(rr,limit=False):
        # The back of the dressing follows the same curve as the core.
        path=[]
        for j,x in enumerate(centers):
            edge=acos(half/rr) if limit else 0.
            start=pi-(edge if j else 0.)
            end=edge if j<n-1 else 0.
            for k in range(23):
                if j and limit and not k:continue
                a=start+(end-start)*k/22.
                path.append((x+rr*cos(a),height+rr*sin(a)) if limit else intrados(j,a,rr))
        return path

    inside=section(radius+.006)
    outside=section(radius+.303,True)
    # One continuous bed, including the underside between the two facings.
    p.profile('OldBrick',inside+[(inside[-1][0],peak),(inside[0][0],peak)],0.,.765)
    for face in (-1,1):
        p.profile('Mortar',inside+outside[::-1],face*.3945,.024)


def _civic_stones(p,j,n,bay,height,r,face):
    half=bay*.5
    center=(j+.5)*bay-.5*n*bay
    radius=half-.087
    lift=.048*1.843*r

    def cut(section,s):
        # Dress only the first owner. Reflect its trimmed outline, leaving
        # no pair of internal faces or depth tie on the centre plane.
        plane=center+s*half
        if all((x-plane)*s<0 for x,z in section):return section
        if s<0:return []
        path=[]
        x0,z0=section[-1]
        for x,z in section:
            if (x<plane)!=(x0<plane):
                path.append((plane,z0+(z-z0)*(plane-x0)/(x-x0)))
            if x<plane:path.append((x,z))
            x0,z0=x,z
        if len(path)<3:return []
        k=next(i for i,a in enumerate(path) if a[0]==path[i-1][0]==plane)
        path=path[k:]+path[:k]
        return path+[(2*plane-x,z) for x,z in path[-2:0:-1]]

    for i in range(25):
        # Keep both draws even where the neighbouring bay owns the stone.
        depth=.128+p.rng.uniform(-.01,.01)
        shade=.93*p.rng.uniform(.79,1.08)
        step=pi/25
        angles=[i*step+.008/radius+k*(step-.016/radius)/3 for k in range(4)]
        s=1 if i<12 else -1
        joined=j+s in range(n)
        path=[]
        for side in (0,1):
            rad=radius+side*.312*(1.14 if i==12 else 1.)
            for a in (angles if not side else angles[::-1]):
                z=rad*sin(a)
                t=max(0.,1.-z/.84) if joined else 0.
                f=t*t*(3.-2.*t)
                path.append((center+rad*cos(a)-(0. if side else s*.092*f),height+z+lift*f))
        if joined:path=cut(path,s)
        if path:
            p.profile('Limestone' if (i-12)%4==0 else 'RedBrick',
                      path,face*(.4065+depth*.5),depth,shade)
