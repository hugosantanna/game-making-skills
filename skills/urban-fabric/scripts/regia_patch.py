"""Source edit for the identified Regia awnings. Never edits the checkout."""
import ast
import math

from captures import check, sha

ORIGINAL = "284b133bc531e790eb554f5c21abf01a82625555a6eba813838e9d234629ee34"
MODULES = ("mesh_record stonework mason transfer finishes goods openings quarters_palette "
           "house street arcades avenue bread wearing breeze").split()

# Insert within the existing bay loop. The pole tapers from r=29 mm to 92.8%
# of that radius. Both cloth pin lines touch the actual cylindrical supports.
BEARINGS = """        # Resolve the two contact lines once. The heel is a Y coordinate.
        # Keep it independent of each fold's height. Carry the textile over
        # the tapered spar before the free hem starts to take wind.
        heel_y,heel_z=heel_radius+.014,z+.06
        bar_z=z-drop
        # Preserve 2.165 m local clearance with the full 60 mm vertical
        # wind envelope. Only shorten valances with that little headroom.
        hem=min(hem,(bar_z-2.240-.022)/1.087)
        # A trimmed hem cannot absorb the same gust as a full drop.
        allowance=min(1.,hem/.32)
        bow=min(.114,.111*(d-heel_y))
        def bearings(u):
            pole=.029*(1.-.072*((2.*u-1.)*w+w+.134)/(2.*w+.268))+.0008
            a,b=0.,0.
            for _ in range(5):
                y0,z0=heel_y+.0188*sin(a),heel_z+.0188*cos(a)
                y1,z1=d+pole*sin(b),bar_z+pole*cos(b)
                a=atan2(z0-z1+4.*bow,y1-y0)
                b=atan2(z0-z1-4.*bow,y1-y0)
            return y0,z0,y1,z1,pole,b
        pins=[bearings(k/n) for k in range(n+1)]
"""

PANEL = """                y0,z0,y1,z1,pole,tangent=pins[k]
                flap=max(0.,(t-1.-.13)/(.312-.13))
                if t<=1.:
                    y=y0+(y1-y0)*v
                    height=z0+(z1-z0)*v-4.*bow*v*(1.-v)
                    height+=.55*ripple*sin(pi*v)**2
                else:
                    # Intersect the tangent lines. A chord between two
                    # points on a round rail would bury the fabric in wood.
                    turn=(pi*.5-tangent)/3.
                    a=tangent+(j-15.5)*turn if j<19 else pi*.5
                    rr=pole/cos(turn*.5) if j<19 else pole
                    y=d+rr*sin(a)+(.048+.94*ripple)*flap+.027*sin(pi*flap)
                    height=bar_z+rr*cos(a)-hem*flap*scallop
                    height-=.022*flap*cos(55*u+.714*phase)
"""

BINDINGS = """        # Flat turns of binding over the rear edge and the two outer
        # selvages. Their widths and spacing follow the actual cloth span.
        def binding(x,y,h,rod,width):
            for part in range(12):
                def pt(j,side):
                    a=tau*(j%12)/12
                    return (x+side*width*.5,y+rod*sin(a),h+rod*cos(a))
                p.face('Rope',[pt(part,-1),pt(part,1),pt(part+1,1),pt(part+1,-1)],c=.764)
        count=max(3,round(2.*w/.93))
        for tie in range(count+1):
            binding((2.*tie/count-1.)*(w-.017),heel_y,heel_z,.0196,.024)
        for sign in (-1,1):
            binding(sign*(w+.004),d,bar_z,pins[0 if sign<0 else -1][4]+.0021,.027)
"""


def modify(data):
    source = data.decode("utf-8").replace("\r\n", "\n")
    check(sha(source.encode()) == ORIGINAL, "Unknown breeze.py revision. Re-measure support geometry and port the edit manually.")
    start = source.index("        high=radius(")
    finish = source.index("        n=round(", start)
    clean = source[start:finish].replace("high", "heel_radius")
    source = source[:start] + clean + source[finish:]
    source = source.replace("(-sideX*.102,d-.185,-drop-.069)", "(-sideX*.108,d-.012,-drop-.009)")
    source = source.replace("        bottom=0.\n", BEARINGS + "        bottom=0.\n")
    source = source[:source.index("                sag=")] + source[source.index("                scallop="):]
    source = source[:source.index("                y=high+")] + PANEL + source[source.index("                val="):]
    source = source.replace("+edge**1.53", "+allowance*flap**1.53").replace("(x,y,high)", "(x,y,height)")
    source = source.replace("min(bottom,high) if bottom else high", "min(bottom,height) if bottom else height")
    source = source.replace("        assert bottom>", BINDINGS+"        assert bottom>")
    compile(source, "breeze.py", "exec")
    return source


def specs(data):
    source = data.decode("utf-8").replace("\r\n", "\n")
    check(sha(source.encode()) == ORIGINAL, "Unknown support schedule")
    fn = next(f for f in ast.parse(source).body if getattr(f, "name", "") == "canopies")
    literal = next(row.value for row in fn.body if isinstance(row, ast.Assign)
                   and getattr(row.targets[0], "id", "") == "plan")
    rows = ast.literal_eval(literal)
    out = {}
    for i, (side, left, right, z, span, drop, tint) in enumerate(rows):
        small = left < -54
        if small:
            fall = max(0., z - 3.292)
            z -= fall
            drop -= fall
        r, h = (.291, 4.103) if small else (.331, 5.473)
        f = min(1., max(0., (z+.038-r*1.477)/(h-r*3.624)))
        heel = r*(1.-.122*f+.042*math.sin(math.pi*f))+.006
        w = (right-left)*.5 - .17
        out["Suncloth%02d" % i] = dict(rear=[heel+.014, z+.06], front=[span+.35, z-drop],
                                        half_width=w, columns=round(w*21))
    check(len(out) == 12, "Expected full Suncloth kit")
    return out
