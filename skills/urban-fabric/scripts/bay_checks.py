"""Inspect exported Suncloth triangles. All dimensions in metres unless labelled."""
import json
import math
import struct

import numpy as np

from captures import axes, check, sha

VERT = np.dtype([("xyz","<3f"), ("normal","<3f"), ("uv","<2f"),
                 ("detail","<2f"), ("rgba","4u1")])


def mesh(payload, meta):
    check(len(payload) >= 16, "Incomplete .regia header")
    magic, nv, nf, nm = struct.unpack_from("<4i", payload)
    check(magic == 115023 and min(nv, nf, nm) > 0 and nm == len(meta["materials"])
          and nf == meta["triangles"] and len(payload) == 16 + 44*nv + 16*nf,
          "Unexpected .regia version, size or material count")
    sig = {k: v for k, v in meta.items() if k != "hash"}
    check(sha(json.dumps(sig, sort_keys=True).encode() + payload) == meta["hash"],
          "Mesh signature does not match its scene")
    v = np.frombuffer(payload, VERT, nv, offset=16)
    f = np.frombuffer(payload, "<i4", nf*4, offset=16 + 44*nv).reshape(-1,4)
    check(f.min() >= 0 and f[:,:3].max() < nv and f[:,3].max() < nm, "Invalid face index")
    check(all(np.isfinite(v[k]).all() for k in ("xyz", "normal", "detail", "uv")), "Nonfinite geometry")
    check(meta["materials"] == ["Rope", "WallBeech", "LinenTension"], "Unexpected support slots")
    return v, f


def vertices(v, f):
    return v[np.unique(f[f[:,3] == 2,:3].ravel())]


def grid(v, f, spec):
    # Collapse actual per-corner UV duplicates. Last two irregular rows
    # intentionally have tooth-sized omissions at some original worn edges.
    panel = vertices(v, f)
    u, cols = np.unique(panel["uv"][:,0], return_inverse=True)
    t, rows = np.unique(panel["uv"][:,1], return_inverse=True)
    check(len(t) == 29 and len(u) == spec["columns"] + 1, "Unexpected panel UV lattice")
    g = np.empty((len(t), len(u), 4), dtype=float)
    g.fill(np.nan)
    v4 = np.column_stack([panel["xyz"], panel["rgba"][:,3]/255.])
    g[rows, cols] = v4
    check(np.allclose(v4, g[rows, cols], atol=1e-6, rtol=0), "Split pin position or weight at one UV")
    check(np.isfinite(g).all(), "Missing panel knot")
    return g


def world(xyz, actor):
    r = math.radians(actor[4])
    c, s = math.cos(r), math.sin(r)
    return (xyz * actor[5:8]) @ np.array([[c,s,0],[-s,c,0],[0,0,1]]) + actor[1:4]


def projected(v, f, actor, photo):
    points = world(v["xyz"].astype(float), actor)
    z, x, y = ((points-photo["eye_m"]) @ np.asarray(axes(photo)).T).T
    w, h = photo["viewport"]
    foc = w/(2*math.tan(math.radians(photo["fov"])/2))
    xx, yy = w/2 + foc*x/np.maximum(z, .001), h/2 - foc*y/np.maximum(z, .001)
    # Conservative footprint. This is not an occlusion or visibility test.
    use = f[f[:,3] == 2,:3]
    px, py = xx[use], yy[use]
    shown = ((z[use].max(1) > .001) & (px.max(1) >= 0) & (px.min(1) < w)
             & (py.max(1) >= 0) & (py.min(1) < h))
    if not shown.any():
        return None
    ii = use[shown].ravel()
    box = (max(0,xx[ii].min()),max(0,yy[ii].min()),min(w,xx[ii].max()),min(h,yy[ii].max()))
    return dict(candidate=actor[0], bounds_px=[round(float(a),1) for a in box],
                nearest_m=round(float(max(.001,z[ii].min())),3))


def minimum_normal(t):
    n = np.cross(t[:,1]-t[:,0], t[:,2]-t[:,0])
    length = np.linalg.norm(n,axis=1)
    check(length.min() > 1.e-8, "Degenerate cloth triangle")
    return n / length[:,None], length


def min_clearance(tri, spec, front=True):
    # Project a whole triangle onto the YZ cross-section of a tapered rail.
    # As radius is positive and affine in X, the divided points still span
    # a convex triangle. The nearest edge or an interior axis hit is exact.
    w=spec["half_width"]
    r=(.029*(1.-.072*(tri[:,:,0]+w+.134)/(2*w+.268))
       if front else np.full(tri.shape[:2],.018))
    c=spec["front" if front else "rear"]
    q=(tri[:,:,1:]-c)/r[:,:,None]
    e=np.roll(q,-1,axis=1)-q
    t=(-(q*e).sum(axis=2)/np.maximum((e*e).sum(axis=2),1.e-22)).clip(0,1)
    nearest=np.linalg.norm(q+e*t[:,:,None],axis=2).min(axis=1)
    signs=q[:,:,0]*e[:,:,1]-q[:,:,1]*e[:,:,0]
    nearest[(signs.min(axis=1)>0)|(signs.max(axis=1)<0)]=0.
    low=np.where(nearest<1.,r.max(axis=1),r.min(axis=1))
    return float(((nearest-1.)*low).min())


def wind_triangles(tri, weights, actor, t):
    # Mirror the Regia material expression in world cm at the original vertices.
    p = world(tri, actor)*100.
    def wave(speed, vector):
        return np.sin(2*math.pi*(p @ np.asarray(vector) + t*speed))[:,:,None]
    a = wave(.348,[.0016,.0012,.00075])
    b = wave(.836,[.00473,-.00328,-.00317])
    c = wave(1.163,[.01364,-.00706,-.00467])
    g = .743 + .251*wave(.129,[.000271,.000087,.000163])
    disp = g*(a*[3.14,7.652,2.95]+b*[-1.12,2.17,2.04]) + c*[.404,1.42,1.01]
    return (p + disp*weights[:,:,None])/100.


def measures(v, f, spec, actor, wind):
    g = grid(v, f, spec)
    xyz = g[:,:,:3]
    rear = np.linalg.norm(xyz[0,:,1:]-spec["rear"], axis=-1)
    x = xyz[15,:,0]
    r = .029*(1.-.072*(x+spec["half_width"]+.134)/(2*spec["half_width"]+.268))
    front = np.linalg.norm(xyz[[15,19],:,1:]-spec["front"], axis=-1)
    tri_i = f[f[:,3]==2][:,[0,2,1]]
    tri = v["xyz"][tri_i].astype(float)
    n, lengths = minimum_normal(tri)
    rail=min_clearance(tri,spec)
    line=min_clearance(tri,spec,False)
    edges = np.linalg.norm(tri-np.roll(tri,1,axis=1),axis=2)
    panel = np.diff(xyz[:16,:,1],axis=0)
    pin_mm = float(max(abs(rear-.018).max(), abs(front-r).max())*1000)
    angles = (v["normal"][tri_i[:,0]]*n).sum(axis=1)
    top = np.ptp(xyz[0,:,1])
    weights = v["rgba"][tri_i,3].astype(float)/255
    # This is a local datum clearance bound, not headroom over surveyed terrain.
    bound = float((xyz[:,:,2]-.060*g[:,:,3]).min())
    metrics = dict(triangles=len(tri_i), rear_drift_mm=round(float(top)*1000,3),
                   max_pin_error_mm=round(pin_mm,4),
                   longest_edge_m=round(float(edges.max()),5),
                   min_rail_clearance_mm=round(rail*1000,4),
                   min_line_clearance_mm=round(line*1000,4),
                   max_pin_alpha=int(round(float(g[[0,15,16,17,18,19],:,3].max())*255.)),
                   reverse_intervals=int((panel<=0).sum()), min_advance_m=round(float(panel.min()),6),
                   min_local_z_with_wind_m=round(bound,5),
                   min_normal_agreement=round(float(angles.min()),6),
                   smallest_area_mm2=round(float(lengths.min())*5.e5,4))
    errors = []
    if pin_mm > 1.0:
        errors.append("off-support")
    if min(rail,line)<.0001:
        errors.append("support-pierces-cloth")
    if metrics["max_pin_alpha"]:
        errors.append("moving-support")
    if np.any(panel <= 0):
        errors.append("folded-span")
    if edges.max() > .28:
        errors.append("stretched-face")
    if bound < 2.165:
        errors.append("low-hem")
    if angles.min() < .5:
        errors.append("normal-reversal")
    if wind:
        check(actor[5:8] == [1.,1.,1.], "Recompute wind clearance for scaled placements")
        reference = minimum_normal(world(tri,actor))[0]
        # Wind displacements are bounded by 136 mm even at alpha one.
        # Cull only triangles that cannot possibly get near a support.
        near=(np.min(tri[:,:,1],axis=1)<spec["rear"][0]+.17)|(
              np.max(tri[:,:,1],axis=1)>spec["front"][0]-.17)
        near&=np.any(weights>0,axis=1)
        yaw=math.radians(actor[4])
        co,si=math.cos(yaw),math.sin(yaw)
        inv=np.array([[co,-si,0],[si,co,0],[0,0,1]])
        closest=min(rail,line)
        least = 1.
        for t in np.linspace(0, 17, wind, endpoint=False):
            moving = wind_triangles(tri, weights, actor, t)
            least = min(least, float((minimum_normal(moving)[0]*reference).sum(axis=1).min()))
            q=(moving[near]-actor[1:4])@inv
            if len(q):
                closest=min(closest,min_clearance(q,spec),min_clearance(q,spec,False))
        metrics.update(wind_samples=wind, min_wind_normal_dot=round(least,5),
                       min_wind_support_mm=round(closest*1000,4))
        if least <= 0:
            errors.append("wind-inversion")
        if closest<0.:
            errors.append("wind-intersection")
    metrics.update(errors=errors)
    return metrics


def compare(original, candidate, spec, actor, cameras, wind):
    (v0, f0), (v1, f1) = original, candidate
    w=spec["half_width"]
    ties=max(3,round(2*w/.93))+3
    check(len(v1)==len(v0)+48*ties and len(f1)==len(f0)+24*ties and
          np.array_equal(f0,f1[:len(f0)]) and np.all(f1[len(f0):,3]==0) and
          f1[len(f0):,:3].min()>=len(v0),"Unexpected topology or material change")
    check(len(f1)<=len(f0)*1.025,"Binding budget exceeded")
    rigid = np.unique(f0[f0[:,3] != 2,:3])
    changed=rigid[v0[rigid]!=v1[rigid]]
    check(len(changed)==84 and not np.intersect1d(changed,f0[f0[:,3]==1,:3]).size,
          "Only the two seven-sided lower stays may change. Preserve all timber.")
    stays=[]
    for seq in changed.reshape(2,42):
        check(np.all(np.diff(seq)==1),"Unexpected stay grouping")
        def end_gap(v):
            foot=v["xyz"][seq[:7]].astype(float).mean(axis=0)
            tip=v["xyz"][seq[7:14]].astype(float).mean(axis=0)
            pole=.029*(1.-.072*(tip[0]+w+.134)/(2*w+.268))
            check(abs(tip[0])<w+.134,"Stay misses rail end")
            return foot,float(np.linalg.norm(tip[1:]-spec["front"])-pole)
        a,old_gap=end_gap(v0)
        b,new_gap=end_gap(v1)
        check(np.linalg.norm(a-b)<.00001 and old_gap>.05 and -.02<new_gap<0.,
              "Lower stay foot moved or tip detached")
        stays.append([round(old_gap*1000,2),round(new_gap*1000,2)])
    cloth=np.unique(f0[f0[:,3]==2,:3])
    check(np.array_equal(v0["uv"][cloth],v1["uv"][cloth]) and
          np.array_equal(v0["rgba"][:,:3],v1["rgba"][:len(v0),:3]),
          "Original UV or dye changed")
    before = measures(v0, f0, spec, actor, 0)
    after = measures(v1, f1, spec, actor, wind)
    check("off-support" in before["errors"] and "stretched-face" in before["errors"],
          "Affected revision no longer reproduced")
    check(not after["errors"], actor[0]+" failed: "+str(after))
    return dict(actor=actor, before=before, after=after, bindings=ties,
                lower_stay_tip_to_rail_mm=stays,added_triangles=24*ties,
                projected={p["stem"]: [projected(v,f,actor,p) for v,f in (original,candidate)] for p in cameras})
