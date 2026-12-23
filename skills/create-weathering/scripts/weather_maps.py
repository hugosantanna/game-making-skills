"""Bake compact, linear masks and sRGB ground textures. No external art files."""
import csv
import io
import json
import math
import struct
import zlib

import numpy as np

from weather_surface import Grid, F, sat, smooth, bell, resize, allowed, relief, ruts, tracks, paving, runoff, rain, standing_water
from weather_plan import STATES, world, need, sign

TRACE = {
    "muck":(67,49,25), "blood":(92,23,16), "dye":(32,62,95), "ash":(48,45,43),
    "clay":(191,132,90), "grease":(98,68,31), "grain":(211,174,101), "effluent":(59,64,31)
}
CHANNELS = {
    "albedo":"sRGB ground colour",
    "physical":"linear R roughness, G dampness, B standing water",
    "wear":"linear R earth or mud, G moss, B ground-in grime",
    "access":"linear R weathering influence, G trade spill allowed, B threshold polish",
    "tracks":"linear R wheel ruts, G shoe prints, B hoof prints",
    "traces":"linear R trade residue, G open gutter, B spill placement allowed",
    "normal":"tangent space XYZ, +Y follows local street left, OpenGL green",
}


def json_bytes(doc):
    return (json.dumps(doc,indent=2,ensure_ascii=False,allow_nan=False)+"\n").encode("utf8")


def png(array):
    """Encode a generated RGB raster in row order, +Y first."""
    a=np.ascontiguousarray(np.rint(np.clip(array,0,255)),dtype=np.uint8)
    h,w,channels=a.shape
    assert channels==3
    def chunk(k,payload):
        return struct.pack(">I",len(payload))+k+payload+struct.pack(">I",zlib.crc32(k+payload))
    scan=np.zeros((h,1+3*w),np.uint8)
    scan[:,1:]=a.reshape(h,-1)
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+
            chunk(b"IDAT",zlib.compress(scan.tobytes(),5))+chunk(b"IEND",b""))


def packed(*layers):
    return png(np.stack(layers,axis=-1)*255)


def tint(dst,value,factor):
    f=sat(factor)[:,:,None]
    dst[:]=dst*(1-f)+np.asarray(value,dtype=F)*f


def normals(h, pitch, water):
    sy,sx=np.gradient(h,pitch[1],pitch[0])
    # V grows towards the left side of the street, opposed to raster row order.
    sx*=-(1-water*.98)
    sy*=(1-water*.98)
    norm=1/np.sqrt(1+sx*sx+sy*sy)
    return packed(sx*norm*.5+.5,sy*norm*.5+.5,norm*.5+.5)


def bake(p,ppm=72,states=STATES):
    """Yield file pairs incrementally. Street coordinates and weather states share a base."""
    d=p["street"]
    need(type(ppm) is int and 16<=ppm<=192,"Choose 16–192 pixels per metre.")
    need(states and len(set(states))==len(states) and all(s in STATES for s in states),"Pick distinct weather states.")
    need((d["length_m"]*ppm+1)*(d["width_m"]*ppm+1)<=5_000_000 and max(d["length_m"],d["width_m"])*ppm<=8191,
         "Lower --ppm or split this road. Each texture supports at most 5 million pixels and 8192 per side.")
    p["states"]=list(states)
    terrain_ppm=max(5,min(20,math.floor(math.sqrt(360000/(d["length_m"]*d["width_m"])))))
    geom,g=Grid(d,terrain_ppm),Grid(d,ppm)
    z,spill=relief(p,geom)
    p["textures"]=dict(width=g.cols,height=g.rows,ppm=ppm,channels=CHANNELS,
                       uv="U follows +X, V follows +Y. Pixel (0,0) is the start of the left verge.")
    p["geometry"]=dict(rows=geom.rows,cols=geom.cols,format="little-endian float32 metres, top left first, row major",
                       pitch_m=list(geom.pitch),z_min_m=round(float(z.min()),5),z_max_m=round(float(z.max()),5))
    p["snapshots"]={}
    yield "elevation.f32",z.astype("<f4").tobytes()
    for o in p["details"]:
        base=geom.at(z,o["x"],o["y"])
        o.update(z_m=round(base,6),unreal_cm=world(d,o["x"],o["y"],base),
                 unreal_yaw_deg=round(-d["heading_deg"]-o["yaw_deg"],3))
    gate=allowed(g,d)
    gutter=bell((abs(g.y)-p["gutter_y_m"])/.164)*gate*min(1.,d.get("gutter_depth_cm",3.)/3.)
    polish=g.empty()
    for shop in d["shops"]:
        x,y=shop["door"],sign(shop["side"])*g.width/2
        view,dx,dy=g.window(x,y,d["door_width_m"]*.7+1.2)
        foot=bell(dx/(d["door_width_m"]*.31))*bell(dy/.82)
        np.maximum(polish[view],foot,out=polish[view])
    polish*=gate*d["feet"]
    broad=g.noise("patches",1.12)
    mid=g.noise("grit",.205)
    fine=g.noise("grain",.041)
    grit=g.noise("sand",.013)
    warp=g.noise("silt",.072)
    band=sat((abs(g.y)-d["clear_m"]*.43)/max(.6,(d["width_m"]-d["clear_m"])*.56))
    rut,dist=ruts(g,d)
    sole,hoof=tracks(g,d)
    rut*=gate*sat(1+.18*mid+.24*fine)
    sole*=gate
    hoof*=gate
    face,stone,crack=paving(g,d)
    neglect=1-d["upkeep"]
    # Material transitions are broad. Traffic cuts two clearer parallel lines.
    if d["surface"]=="earth":
        soil=gate*(.98-.07*face)
    elif d["surface"]=="mixed":
        soil=gate*smooth(-.46,.62,1.05*broad+.47*mid+.26*fine+.20*warp+rut*.98+.26*band
                         -.35+.46*neglect+(1-face)*.17)*(.50+.50*neglect)
        # Traffic mixes fine clay into rough aggregates, most visibly at the shoulders.
        soil=sat(soil+gate*smooth(.06,.61,.54*mid+.31*warp+.24*grit+.23*band)*.21*neglect)
    else:
        soil=gate*sat((.34*band+.35*gutter+.14*(1-face)+.17*rut+.19*broad+.11*mid-.20)*neglect)
    soil=sat(soil+.29*gutter)
    moss=gate*sat(smooth(.36,.91,.55*band+.35*broad+.33*mid+.22*warp+.21*fine)
                  *(.26+.74*neglect)*(1-.85*face+.32*gutter)
                  *dict(spring=1.,summer=.83,autumn=.95,winter=.46)[d["season"]])
    age=gate*sat((.24+.39*band+.23*broad+.15*mid+.17*warp+.46*(1-face)+.55*gutter)
                 *(.09+.97*p["dirt"]))
    fissure=gate*sat(crack*(.28+neglect))
    print_depth=sat(sole+.89*hoof)
    # Hard, regularly swept flags take polish. Mud retains the deeper impressions.
    print_depth*=sat(.12+soil+.36*neglect)
    polish*=sat(face+.19*mid)*(1-soil*.55)
    # Dry stone has warm variation in the faces, cool mortar and sunken chipped joints.
    tone=stone*23+mid*12+fine*15+grit*18+9*broad-45*fissure
    stone_rgb=np.stack((tone+149+stone*6,tone+141,tone+126-stone*7),axis=-1)
    tint(stone_rgb,(86,78,65),(1-face)*.94)
    earth_value=mid*13+fine*12+grit*14+warp*8+broad*9
    dust=np.stack((earth_value+129,earth_value+94,earth_value+62),axis=-1)
    tint(stone_rgb,dust,soil)
    tint(stone_rgb,(72,55,36),age*.62)
    tint(stone_rgb,(88,96,43),moss*.96)
    tint(stone_rgb,(71,47,30),sat(rut*.29+print_depth*(.35+.5*soil)))
    tint(stone_rgb,(53,57,42),gutter*.59)
    tint(stone_rgb,(217,197,158),smooth(.62,.9,grit)*soil*.35)
    topo=((face*.010+stone*.0026-.004*fissure)*(1-.84*soil)+grit*(.0019+.0016*soil)+fine*.0031+
          warp*.0031+mid*.0034-soil*.002-(.004+.006*soil)*print_depth-.004*rut)
    topo-=.0021*polish
    yield "tracks.png",packed(rut,sole,hoof)
    yield "wear.png",packed(soil,moss,age)
    deposits=runoff(g,p)
    spill_gate=allowed(g,d,"spill")
    yield "access.png",packed(gate,spill_gate,polish)
    for state in states:
        wet,mm=rain(d,state)
        water=standing_water(p,geom,z,spill,state)
        yield f"{state}/depth.f32",water.astype("<f4").tobytes()
        depth=resize(water,g.rows,g.cols)
        # Surviving pools flatten the ripples of stone and interrupt the rut edge.
        pool=smooth(.00035,.0029,depth+(warp+fine)*.00045)*smooth(0,.0008,depth)*gate
        moisture=gate*sat(wet*(.69+.25*mid+.16*fine+.18*broad+.31*soil+.19*age+.21*gutter)+
                          np.sqrt(sat(depth/.003))*.81+rut*.16*wet)
        if state=="drying" and d["drying_hours"]>0:
            patch=smooth(-.1,.55,moisture+.21*mid+.1*fine+.25*age+.10*gutter)
            elapsed=min(1.,d["drying_hours"])
            moisture*=patch if elapsed==1 else 1-elapsed*(1-patch)
        moisture=np.maximum(moisture,pool)
        rgb=stone_rgb.copy()
        # Channel stain remains after evaporation. Reflected sky comes from the renderer.
        sludge=sat(gutter*(.47+.30*mid+.24*warp+.41*age))
        tint(rgb,(51,48,29),sludge)
        stains=g.empty()
        for view,s,blob,trail in deposits:
            kind=s["kind"]
            wash=1-.24*wet
            film=(blob*wash+trail*(.24+.72*wet))*(1+.32*warp[view]+.19*fine[view])
            level=spill_gate[view]*sat(film*s["strength"]*1.33)
            tint(rgb[view],TRACE[kind],level)
            np.maximum(stains[view],level,out=stains[view])
        rgb*=1-(moisture*(.29+.18*soil))[:,:,None]
        # Dark capillary edges make small puddles read against the bed.
        rim=smooth(.00004,.00052,depth)*(1-pool)*gate
        tint(rgb,(37,29,21),.37*rim)
        tint(rgb,(192,166,125),smooth(.62,.95,grit)*soil*gate*.22*(1-pool))
        tint(rgb,(49,45,33),pool*.37)
        rough=sat(.79+.104*mid+.11*grit+.045*stone+.071*soil-.365*moisture-.06*age-.072*stains-.17*polish)
        rough=rough*(1-pool)+pool*(.058+.026*fine)
        yield f"{state}/albedo.png",png(rgb)
        yield f"{state}/physical.png",packed(rough,moisture,pool)
        yield f"{state}/traces.png",packed(stains,gutter,spill_gate)
        yield f"{state}/normal.png",normals(topo,g.pitch,pool)
        # Veil used for material choice on the 3D scatter, sampled at ground vertices.
        yield f"{state}/wetness.u8",np.rint(resize(moisture,geom.rows,geom.cols)*255).astype("u1").tobytes()
        dx,dy=geom.pitch
        def metric(x):
            return round(float(x),5)
        p["snapshots"][state]=dict(wet_factor=round(wet,5),effective_rain_mm=round(mm,4),
            pooled_m2=metric(np.mean(water>.001)*g.length*g.width),
            max_depth_mm=metric(1000*np.max(water)),mean_wetness=metric(moisture.mean()),
            mud_m2=metric(np.mean((soil>.44)&(moisture>.30))*g.length*g.width),
            water_m3=metric(np.mean(water)*g.length*g.width))
    yield "weather.json",json_bytes(p)
    buf=io.StringIO(newline="")
    w=csv.writer(buf,lineterminator="\n")
    w.writerow(["id","kind","source","x_m","y_m","z_m","radius_m","unreal_x_cm","unreal_y_cm","unreal_z_cm","unreal_yaw_deg","seed"])
    for o in p["details"]:
        w.writerow([o[k] for k in ("id","kind","source","x","y","z_m","radius_m")]+o["unreal_cm"]+[o["unreal_yaw_deg"],o["seed"]])
    yield "placements.csv",buf.getvalue().encode("utf8")
