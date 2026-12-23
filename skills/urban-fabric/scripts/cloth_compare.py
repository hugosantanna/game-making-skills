"""Before/after study of exported .regia cloth meshes. Blender 5.3+, headless.

Read-only on every input. Renders the exact exported triangles of two versions
under one light, from recorded game cameras plus one fitted close oblique
(and an optional tight detail), and writes measurements to report.json.

    blender -b --factory-startup --disable-autoexec --python-exit-code 1 \\
        --python cloth_compare.py -- \\
        --original-dir SCENE --candidate-dir SCENE --candidate-export export.json \\
        --cameras cameras.json --output NEW_DIR [--photos-dir DIR] [options]

.regia, little endian: int32 x4 (115023, nv, nf, materials); nv x 44 bytes
(position, normal: 3 float32 each; uv, detail: 2 float32 each; RGBA u8);
nf x int32 x4 (i, k, j, material). Colour is linear RGB; alpha is wind weight
and is never used as opacity. Units are metres.

World space is left-handed (Unreal). Blender is right-handed. Every position,
normal and camera axis is mirrored once, (x, y, z) -> (x, -y, z). The mirror
turns the reversed file winding into outward winding, so indices are untouched.

Schematic, not exported: the ground plane, and the plain grey columns, whose
axes and radii are read from the exported lashing rings.
"""
import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

MAGIC = 115023
VERTEX = np.dtype([('pos', '<f4', 3), ('normal', '<f4', 3), ('uv', '<f4', 2),
                   ('detail', '<f4', 2), ('rgba', 'u1', 4)])
MIRROR = np.array([1., -1., 1.])
VERSIONS = ('before', 'after')


def arguments():
    p = argparse.ArgumentParser(prog='cloth_compare.py', description=__doc__.split('\n')[0])
    a = p.add_argument
    a('--original-dir', type=Path, required=True)
    a('--candidate-dir', type=Path, required=True)
    a('--candidate-export', type=Path, required=True, help='JSON with "actors" and "meshes"')
    a('--cameras', type=Path, required=True)
    a('--output', type=Path, required=True, help='must not exist yet')
    a('--original-world', type=Path, help='default: ORIGINAL_DIR/world.json')
    a('--photos-dir', type=Path, help='game photos named <stem>.png/.txt, for the camera check')
    a('--photo-mask', action='append', default=[], metavar='X0,Y0,X1,Y1',
      help='photo rectangle to ignore in the camera check, such as a HUD; repeatable')
    a('--close-actor', help='default: first actor in the export')
    a('--close-azimuth', type=float, default=35., help='degrees off the front of the cloth')
    a('--close-elevation', type=float, default=22.)
    a('--close-fov', type=float, default=38.)
    a('--detail-fov', type=float, default=0., help='also render a tight view of the near rail end, such as 9')
    a('--size', default='1600x900', help='size of the close view; game views use their own')
    a('--samples', type=int, default=256)
    a('--threads', type=int, default=4)
    a('--sun-pitch', type=float, default=-35., help='direction light travels, game degrees')
    a('--sun-yaw', type=float, default=-71.)
    a('--sun-strength', type=float, default=3.)
    a('--sky-strength', type=float, default=.65)
    a('--linen-mean', default='0.738,0.738,0.738', help='linear mean of the cloth/rope texture')
    a('--wood-mean', default='0.152,0.128,0.100', help='linear mean of the timber texture')
    a('--no-columns', action='store_true')
    a('--no-blend', action='store_true')
    a('--checks-only', action='store_true', help='measure and save, but do not render')
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def triple(text):
    v = tuple(float(x) for x in text.split(','))
    if len(v) != 3:
        raise ValueError('expected three numbers: ' + text)
    return v


# ---------------------------------------------------------------- input

class Piece:
    """One exported mesh, in its own left-handed local space."""

    def __init__(self, path, meta):
        raw = Path(path).read_bytes()
        magic, nv, nf, nm = (int(v) for v in np.frombuffer(raw, '<i4', 4))
        if magic != MAGIC or len(raw) != 16 + 44 * nv + 16 * nf:
            raise ValueError(f'{path}: not a valid .regia file')
        self.verts = np.frombuffer(raw, VERTEX, nv, 16)
        self.faces = np.frombuffer(raw, '<i4', nf * 4, 16 + 44 * nv).reshape(-1, 4)
        self.names = meta['materials']
        self.pos = self.verts['pos'].astype(float)
        f = self.faces
        if not all(np.isfinite(self.verts[k]).all() for k in ('pos', 'normal', 'uv')):
            raise ValueError(f'{path}: non-finite vertex')
        if f[:, :3].min() < 0 or f[:, :3].max() >= nv or f[:, 3].min() < 0 or f[:, 3].max() >= nm:
            raise ValueError(f'{path}: index out of range')
        if len(self.names) != nm:
            raise ValueError(f'{path}: {nm} materials in file, {len(self.names)} in JSON')
        a, b, c = (self.pos[f[:, k]] for k in range(3))
        cross = np.cross(b - a, c - a)
        agree = -np.einsum('ij,ij->i', cross, self.verts['normal'][f[:, 0]])
        bbox = np.array([self.pos.min(0), self.pos.max(0)])
        self.checks = dict(
            vertices=nv, triangles=nf, sha256=hashlib.sha256(raw).hexdigest(),
            triangles_match_json=nf == meta['triangles'],
            bbox_error_m=float(np.abs(bbox - np.array(meta['bbox'])).max()),
            zero_area_triangles=int((np.linalg.norm(cross, axis=1) < 1e-10).sum()),
            normals_against_winding=int((agree < 0).sum()))

    def material_faces(self, wanted):
        slots = [i for i, n in enumerate(self.names) if kind(n) in wanted]
        return self.faces[np.isin(self.faces[:, 3], slots)]


def kind(name):
    low = name.lower()
    if 'linen' in low or 'cloth' in low:
        return 'cloth'
    return 'rope' if 'rope' in low else 'timber'


# ---------------------------------------------------------- measurement

def components(piece, faces):
    """Vertex positions of each connected solid, after welding duplicates."""
    if not len(faces):
        return []
    used = np.unique(faces[:, :3])
    _, first, inverse = np.unique(np.round(piece.pos[used], 5), axis=0,
                                  return_index=True, return_inverse=True)
    lookup = np.zeros(len(piece.pos), int)
    lookup[used] = inverse.ravel()
    tri = lookup[faces[:, :3]]
    label = np.arange(len(first))
    while True:                       # propagate the smallest label
        low = label[tri].min(1)
        new = label.copy()
        for k in range(3):
            np.minimum.at(new, tri[:, k], low)
        new = new[new]
        if (new == label).all():
            break
        label = new
    points = piece.pos[used][first]
    return [points[label == i] for i in np.unique(label)]


class Rod:
    """Axis and tapered radius fitted to a long exported solid."""

    def __init__(self, points, material_kind):
        self.kind = material_kind
        centre = points.mean(0)
        axis = np.linalg.svd(points - centre, full_matrices=False)[2][0]
        t = (points - centre) @ axis
        lo, hi = t < t.min() + .02, t > t.max() - .02
        self.a, self.b = points[lo].mean(0), points[hi].mean(0)
        if self.a[0] > self.b[0]:
            self.a, self.b, lo, hi = self.b, self.a, hi, lo
        self.length = np.linalg.norm(self.b - self.a)
        self.axis = (self.b - self.a) / self.length
        self.ra, self.rb = (self.radial(points[m]).max() for m in (lo, hi))

    def radial(self, p):
        d = p - self.a
        return np.linalg.norm(d - np.outer(d @ self.axis, self.axis), axis=1)

    def gap(self, p):
        """Signed distance to the surface; negative is inside, inf is past an end."""
        t = (p - self.a) @ self.axis / self.length
        g = self.radial(p) - (self.ra + (self.rb - self.ra) * t)
        return np.where((t >= 0) & (t <= 1), g, np.inf)


class Supports:
    def __init__(self, piece):
        self.rods, self.rings = [], []
        for name in ('timber', 'rope'):
            for pts in components(piece, piece.material_faces((name,))):
                size = np.ptp(pts, axis=0)
                if size[2] < .06 and min(size[:2]) > .3 and abs(size[0] - size[1]) < .03 * size[0]:
                    middle = (pts.min(0) + pts.max(0)) / 2
                    r = np.hypot(*(pts - middle)[:, :2].T)
                    self.rings.append((middle, (r.min() + r.max()) / 2))
                elif np.linalg.norm(size) > .5:
                    self.rods.append(Rod(pts, name))
        self.bar, self.line = (max((r for r in self.rods if r.kind == name),
                                   key=lambda r: abs(r.axis[0]) * r.length) for name in ('timber', 'rope'))


def measure_cloth(piece, supports, bins=24):
    """How the cloth sits on its two horizontal supports, at rest."""
    f = piece.material_faces(('cloth',))
    corners = piece.pos[f[:, :3]]
    alpha = piece.verts['rgba'][:, 3][f[:, :3]] / 255.
    weights = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1], [.5, .5, 0], [0, .5, .5], [.5, 0, .5],
                        [1 / 3] * 3])
    p = np.einsum('wk,fkx->wfx', weights, corners).reshape(-1, 3)
    wind = np.einsum('wk,fk->wf', weights, alpha).ravel()
    edges = np.linspace(p[:, 0].min(), p[:, 0].max(), bins + 1)
    where = np.clip(np.searchsorted(edges, p[:, 0], 'right') - 1, 0, bins - 1)

    def contact(rod):
        g = rod.gap(p)
        nearest = np.array([g[where == i].min() for i in range(bins)])
        touching = g < .005
        return dict(
            nearest_gap_mm_by_width=[round(1000 * float(x), 1) for x in nearest],
            worst_gap_mm=round(1000 * float(nearest.max()), 1),
            deepest_penetration_mm=round(1000 * max(0., -float(g.min())), 1),
            width_in_contact_5mm=round(float((nearest < .005).mean()), 3),
            width_where_support_breaks_through_1mm=round(float((nearest < -.001).mean()), 3),
            max_wind_weight_in_contact=round(float(wind[touching].max()), 3) if touching.any() else None)

    others = [r for r in supports.rods if r is not supports.bar and r is not supports.line]
    through = max([0.] + [-float(r.gap(p).min()) for r in others])
    return dict(front_rail=contact(supports.bar), rear_line=contact(supports.line),
                deepest_in_other_spars_or_stays_mm=round(1000 * through, 1),
                reach_beyond_rail_m=round(float(p[:, 1].max() - supports.bar.a[1]), 3),
                lowest_point_above_actor_origin_m=round(float(p[:, 2].min()), 3),
                rail_height_m=round(float(supports.bar.a[2]), 3))


# --------------------------------------------------------------- spaces

def axes(pitch, yaw, roll=0.):
    """Unreal camera forward, right and up in left-handed world space."""
    p, y, r = (math.radians(v) for v in (pitch, yaw, roll))
    sp, cp, sy, cy, sr, cr = math.sin(p), math.cos(p), math.sin(y), math.cos(y), math.sin(r), math.cos(r)
    return (np.array([cp * cy, cp * sy, sp]),
            np.array([sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp]),
            np.array([-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]))


def world_points(p, actor):
    _, x, y, z, yaw, sx, sy, sz = actor[:8]
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    p = p * (sx, sy, sz)
    return np.stack([x + c * p[:, 0] - s * p[:, 1], y + s * p[:, 0] + c * p[:, 1], z + p[:, 2]], 1)


class View:
    def __init__(self, name, eye, pitch, yaw, roll, fov, size, only=None, stem=None):
        self.name, self.eye, self.size, self.only, self.stem = name, np.array(eye, float), size, only, stem
        self.pitch, self.yaw, self.roll, self.fov = pitch, yaw, roll, fov
        self.forward, self.right, self.up = axes(pitch, yaw, roll)

    def project(self, p):
        """Reference pinhole projection, independent of Blender. Pixels and depth."""
        d = np.atleast_2d(p) - self.eye
        depth = d @ self.forward
        scale = self.size[0] / 2 / math.tan(math.radians(self.fov) / 2)
        with np.errstate(divide='ignore', invalid='ignore'):
            return np.stack([self.size[0] / 2 + scale * (d @ self.right) / depth,
                             self.size[1] / 2 - scale * (d @ self.up) / depth], 1), depth

    def add_camera(self, scene):
        data = bpy.data.cameras.new(self.name)
        data.sensor_fit = 'HORIZONTAL'
        data.angle = math.radians(self.fov)
        data.clip_start, data.clip_end = .02, 5000.
        self.object = bpy.data.objects.new(self.name, data)
        m = Matrix.Identity(4)
        for col, v in enumerate((self.right, self.up, -self.forward, self.eye)):
            for row in range(3):
                m[row][col] = v[row] * MIRROR[row]
        self.object.matrix_world = m
        scene.collection.objects.link(self.object)


def close_view(args, actor, pieces):
    """One camera that holds both versions, so neither gets a kinder framing."""
    pts = np.concatenate([world_points(p.pos, actor) for p in pieces])
    # Local +Y is the pedestrian side. Look back towards the shaft line.
    yaw = actor[4] - 90. - args.close_azimuth
    size = tuple(int(v) for v in args.size.lower().split('x'))
    middle = (pts.min(0) + pts.max(0)) / 2
    forward = axes(-args.close_elevation, yaw)[0]
    lo, hi = .5, 60.
    for _ in range(40):
        d = (lo + hi) / 2
        view = View('close_' + actor[0], middle - d * forward, -args.close_elevation, yaw, 0.,
                    args.close_fov, size, only=actor[0])
        px, depth = view.project(pts)
        inside = (depth > .1).all() and (np.abs(px / size - .5) < .465).all()
        lo, hi = (lo, d) if inside else (d, hi)
    return view


# ---------------------------------------------------------------- scene

def material(name, colour, rough):
    m = bpy.data.materials.new(name)
    m.use_backface_culling = False
    nodes, links = m.node_tree.nodes, m.node_tree.links
    shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = min(1., rough)
    shader.inputs['Specular IOR Level'].default_value = .2
    if name.startswith('SCHEMATIC'):
        shader.inputs['Base Color'].default_value = (*colour, 1.)
        return m
    attribute = nodes.new('ShaderNodeAttribute')
    attribute.attribute_name = 'Color'
    tint = nodes.new('ShaderNodeVectorMath')
    tint.operation = 'MULTIPLY'
    tint.inputs[1].default_value = colour
    links.new(attribute.outputs['Color'], tint.inputs[0])
    links.new(tint.outputs[0], shader.inputs['Base Color'])
    return m


def build_mesh(name, piece, materials):
    """Exact vertices and triangles. Nothing is welded, reduced or smoothed."""
    nv, nf = len(piece.verts), len(piece.faces)
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(nv)
    mesh.vertices.foreach_set('co', (piece.verts['pos'] * MIRROR.astype('f4')).ravel())
    mesh.loops.add(nf * 3)
    mesh.loops.foreach_set('vertex_index', piece.faces[:, :3].ravel())
    mesh.polygons.add(nf)
    mesh.polygons.foreach_set('loop_start', np.arange(nf, dtype='i4') * 3)
    for m in piece.names:
        mesh.materials.append(materials[m])
    mesh.polygons.foreach_set('material_index', piece.faces[:, 3])
    colour = mesh.color_attributes.new('Color', 'FLOAT_COLOR', 'POINT')   # linear, no conversion
    colour.data.foreach_set('color', (piece.verts['rgba'].astype('f4') / 255).ravel())
    mesh.update(calc_edges=True)
    mesh.normals_split_custom_set_from_vertices((piece.verts['normal'] * MIRROR.astype('f4')).tolist())
    return mesh


def digest(*arrays):
    return hashlib.sha256(b''.join(a.tobytes() for a in arrays)).hexdigest()


def mesh_digest(mesh):
    co = np.empty(len(mesh.vertices) * 3, 'f4')
    index = np.empty(len(mesh.loops), 'i4')
    slot = np.empty(len(mesh.polygons), 'i4')
    rgba = np.empty(len(mesh.vertices) * 4, 'f4')
    mesh.vertices.foreach_get('co', co)
    mesh.loops.foreach_get('vertex_index', index)
    mesh.polygons.foreach_get('material_index', slot)
    mesh.color_attributes['Color'].data.foreach_get('color', rgba)
    return digest(co + 0, index, slot, np.round(rgba * 255).astype('u1'))


def piece_digest(piece):
    return digest((piece.verts['pos'] * MIRROR.astype('f4')).ravel() + 0, piece.faces[:, :3].ravel(),
                  piece.faces[:, 3].astype('i4'), piece.verts['rgba'].ravel())


def frame_digest(piece):
    """Every support vertex and triangle, leaving out the cloth."""
    f = piece.material_faces(('rope', 'timber'))
    return digest(piece.verts[f[:, :3]], f[:, 3])


def place(ob, actor):
    _, x, y, z, yaw, sx, sy, sz = actor[:8]
    ob.matrix_world = Matrix.LocRotScale(
        Vector((x, -y, z)), Matrix.Rotation(-math.radians(yaw), 3, 'Z').to_quaternion(), Vector((sx, sy, sz)))


def schematic_columns(actors, supports, collection, mat, ground):
    """Plain shafts through the lashing rings of the ORIGINAL meshes."""
    shafts = []
    for name, actor in actors.items():
        for centre, radius in supports[name].rings:
            p = world_points(centre[None], actor)[0]
            s = next((s for s in shafts if np.hypot(*(s['xy'] - p[:2])) < .2), None)
            if s is None:
                s = dict(xy=p[:2], rings=[])
                shafts.append(s)
            s['rings'].append((p[2], radius))
    n = 64
    turn = np.arange(n) * 2 * math.pi / n
    for i, s in enumerate(shafts):
        z, r = np.array(sorted(s['rings'])).T
        levels = [(ground, r[0])] + list(zip(z, r)) + [(z[-1] + .35, r[-1])]
        verts = [(rad * math.cos(t), rad * math.sin(t), h) for h, rad in levels for t in turn]
        faces = [(k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j)
                 for k in range(len(levels) - 1) for j in range(n)]
        faces.append([(len(levels) - 1) * n + j for j in range(n)])
        mesh = bpy.data.meshes.new(f'SCHEMATIC_column_{i:02d}')
        mesh.from_pydata(verts, [], faces)
        mesh.materials.append(mat)
        mesh.polygons.foreach_set('use_smooth', [True] * (len(faces) - 1) + [False])
        ob = bpy.data.objects.new(mesh.name, mesh)
        ob.location = (s['xy'][0], -s['xy'][1], 0)
        collection.objects.link(ob)
    return [dict(x=round(float(s['xy'][0]), 3), y=round(float(s['xy'][1]), 3), rings=len(s['rings']),
                 radius_m=[round(float(f(q for _, q in s['rings'])), 3) for f in (min, max)]) for s in shafts]


# ---------------------------------------------------------- camera check

def blender_camera_error(scene, view, points):
    """Largest pixel difference between Blender's camera and the reference."""
    scene.render.resolution_x, scene.render.resolution_y = view.size
    bpy.context.view_layer.update()
    px, depth = view.project(points)
    keep = (depth > .1) & (px >= 0).all(1) & (px <= view.size).all(1)
    err = [math.hypot(v.x * view.size[0] - q[0], (1 - v.y) * view.size[1] - q[1])
           for p, q in zip(points[keep], px[keep])
           for v in [world_to_camera_view(scene, view.object, Vector(p * MIRROR))]]
    return dict(points=len(err), max_error_px=round(max(err), 4) if err else None)


def load_image(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    w, h = image.size
    a = np.empty(w * h * image.channels, 'f4')
    image.pixels.foreach_get(a)
    a = a.reshape(h, w, image.channels)[::-1, :, :3].copy()
    bpy.data.images.remove(image)
    return a, a @ np.array([.2126, .7152, .0722], 'f4')


def rail_edges(scene, view, actors, supports, masks, reach=25.):
    """Pixels and image normals along visible outlines of ORIGINAL timber."""
    graph = bpy.context.evaluated_depsgraph_get()
    eye = Vector(view.eye * MIRROR)
    out = []
    for name, actor in actors.items():
        for rod in supports[name].rods:
            if rod.kind != 'timber':
                continue
            t = np.linspace(.03, .97, 300)[:, None]
            axis = world_points(rod.a + (rod.b - rod.a) * t, actor)
            radius = rod.ra + (rod.rb - rod.ra) * t
            side = np.cross(axis - view.eye, axis[-1] - axis[0])
            side /= np.linalg.norm(side, axis=1)[:, None]
            middle = view.project(axis)[0]
            for sign in (-1, 1):
                p = axis + sign * radius * side
                q, depth = view.project(p)
                for a, b, m, d in zip(p, q, q - middle, depth):
                    if not .3 < d < reach or not (15 < b[0] < view.size[0] - 15 and 15 < b[1] < view.size[1] - 15):
                        continue
                    if any(x0 <= b[0] <= x1 and y0 <= b[1] <= y1 for x0, y0, x1, y1 in masks):
                        continue
                    v = Vector(a * MIRROR) - eye
                    if not scene.ray_cast(graph, eye, v.normalized(), distance=max(.01, v.length - .05))[0]:
                        out.append((*b, *(m / max(1e-9, np.hypot(*m)))))
    return np.array(out).reshape(-1, 4)


def edge_offset(grey, edges, span=12):
    """Image shift which best lays projected outlines over real image edges."""
    if len(edges) < 100:
        return dict(edge_samples=len(edges), result='too few visible edges')
    gy, gx = np.gradient(grey)
    q, n = edges[:, :2], edges[:, 2:]
    score = np.empty((2 * span + 1,) * 2)
    for iy in range(-span, span + 1):
        for ix in range(-span, span + 1):
            x = np.clip((q[:, 0] + ix).astype(int), 0, grey.shape[1] - 1)
            y = np.clip((q[:, 1] + iy).astype(int), 0, grey.shape[0] - 1)
            score[iy + span, ix + span] = np.minimum(.15, np.abs(gx[y, x] * n[:, 0] + gy[y, x] * n[:, 1])).mean()
    iy, ix = np.unravel_index(score.argmax(), score.shape)
    return dict(edge_samples=len(edges), best_shift_px=[int(ix - span), int(iy - span)],
                score_at_zero=round(float(score[span, span]), 4), best_score=round(float(score.max()), 4),
                median_score=round(float(np.median(score)), 4))


def overlay(rgb, edges, path):
    a = rgb * .55
    for x, y in edges[:, :2].astype(int):
        a[y, x] = (0., 1., 1.)
    h, w = a.shape[:2]
    image = bpy.data.images.new('overlay', w, h)
    image.pixels.foreach_set(np.concatenate([a, np.ones((h, w, 1), 'f4')], 2)[::-1].astype('f4').ravel())
    image.filepath_raw, image.file_format = str(path), 'PNG'
    image.save()
    bpy.data.images.remove(image)


def photo_record(camera, folder):
    png, txt = (Path(folder) / (camera['stem'] + e) for e in ('.png', '.txt'))
    rows = dict(l.split('=', 1) for l in txt.read_text(encoding='utf-8').splitlines() if '=' in l)
    keys = ('pitch', 'yaw', 'roll', 'fov')
    same = np.allclose([float(v) for v in rows['metres'].split(',')] + [float(rows[k]) for k in keys],
                       camera['eye_m'] + [camera[k] for k in keys], atol=1e-4)
    return png, dict(png_hash_matches=sha(png) == camera.get('png_sha256'),
                     txt_hash_matches=sha(txt) == camera.get('txt_sha256'), txt_equals_cameras_json=bool(same))


# ----------------------------------------------------------------- main

def setup_scene(args):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    r = scene.render
    r.engine = 'CYCLES'
    r.threads_mode, r.threads = 'FIXED', args.threads
    r.resolution_percentage = 100
    r.image_settings.file_format, r.image_settings.color_mode = 'PNG', 'RGB'
    r.use_stamp = False
    r.dither_intensity = 0.
    scene.cycles.device, scene.cycles.samples, scene.cycles.seed = 'CPU', args.samples, 0
    scene.cycles.use_adaptive_sampling = scene.cycles.use_denoising = False
    scene.view_settings.view_transform, scene.view_settings.look = 'Standard', 'None'
    scene.unit_settings.system = 'METRIC'
    sky = bpy.data.worlds.new('Neutral')
    scene.world = sky
    background = next(n for n in sky.node_tree.nodes if n.type == 'BACKGROUND')
    background.inputs['Color'].default_value = (.82, .84, .87, 1.)
    background.inputs['Strength'].default_value = args.sky_strength
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
    sun.data.energy, sun.data.angle, sun.data.color = args.sun_strength, math.radians(1.), (1., .96, .9)
    sun.rotation_mode = 'QUATERNION'
    sun.rotation_quaternion = Vector(axes(args.sun_pitch, args.sun_yaw)[0] * MIRROR).to_track_quat('-Z', 'Y')
    scene.collection.objects.link(sun)
    return scene


def save_and_reopen(path, views, digests):
    placed = {o.name: np.array(o.matrix_world) for o in bpy.context.scene.objects}
    lens = {v.name: v.object.data.angle for v in views}
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, check_existing=False)
    bpy.ops.wm.open_mainfile(filepath=str(path), load_ui=False, use_scripts=False)
    # Viewport-hidden objects are not evaluated on load. Show them to compare.
    for o in bpy.data.objects:
        o.hide_viewport = False
    bpy.context.view_layer.update()
    found = {o.name: np.array(o.matrix_world) for o in bpy.context.scene.objects}
    return dict(
        same_objects=found.keys() == placed.keys(), objects=len(found),
        max_transform_error=float(max(np.abs(found[k] - m).max() for k, m in placed.items())),
        meshes_equal_exported_files=all(mesh_digest(bpy.data.objects[k].data) == d for k, d in digests.items()),
        cameras_equal=all(abs(bpy.data.objects[k].data.angle - a) < 1e-6 for k, a in lens.items()),
        external_files=[i.filepath for i in bpy.data.images if i.filepath] + [l.filepath for l in bpy.data.libraries])


def main():
    args = arguments()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit(f'output already exists: {out}')
    if any(d.resolve() in (out, *out.parents) for d in (args.original_dir, args.candidate_dir)):
        raise SystemExit('output may not be inside an input folder')
    world_path = args.original_world or args.original_dir / 'world.json'
    world, export, cameras = (json.loads(p.read_text(encoding='utf-8'))
                              for p in (world_path, args.candidate_export, args.cameras))
    names = [a[0] for a in export['actors']]
    if len(names)!=len(set(names)) or not names or not all(re.fullmatch(r'[A-Za-z0-9_-]+',n) for n in names):
        raise ValueError("Select an unambiguous set of local mesh names")
    if any(not re.fullmatch(r'[A-Za-z0-9_-]+',c['stem']) for c in cameras):
        raise ValueError("Select a plain F12 filename stem")
    actors = dict(before={a[0]: a for a in world['actors'] if a[0] in names},
                  after={a[0]: a for a in export['actors']})
    if set(actors['before']) != set(names):
        raise SystemExit('candidate actors missing from the original world')
    close = args.close_actor or names[0]
    if close not in names:
        raise SystemExit('unknown --close-actor ' + close)
    folder = dict(before=args.original_dir, after=args.candidate_dir)
    meta = dict(before=world['meshes'], after=export['meshes'])
    watched = {'original world': world_path, 'candidate export': args.candidate_export, 'cameras': args.cameras}
    watched.update({f'{v} {n}': folder[v] / f'{n}.regia' for v in VERSIONS for n in names})
    if args.photos_dir:
        watched.update({c['stem'] + e: args.photos_dir / (c['stem'] + e) for c in cameras for e in ('.png', '.txt')})
    hashes = {k: sha(p) for k, p in watched.items()}

    pieces = {v: {n: Piece(folder[v] / f'{n}.regia', meta[v][n]) for n in names} for v in VERSIONS}
    supports = {v: {n: Supports(p) for n, p in pieces[v].items()} for v in VERSIONS}
    report = dict(
        blender=bpy.app.version_string, versions=dict(before='original', after='candidate'),
        same_placement=all(actors['before'][n][:8] == actors['after'][n][:8] for n in names),
        ropes_and_timber_identical={n: frame_digest(pieces['before'][n]) == frame_digest(pieces['after'][n])
                                    for n in names},
        cloth={v: {n: measure_cloth(pieces[v][n], supports[v][n]) for n in names} for v in VERSIONS},
        imports={v: {n: p.checks for n, p in pieces[v].items()} for v in VERSIONS})

    scene = setup_scene(args)
    r = scene.render
    linen, wood = triple(args.linen_mean), triple(args.wood_mean)
    defs = {**world['materials'], **export.get('materials', {})}
    materials, used = {}, {}
    for m in sorted({m for v in VERSIONS for p in pieces[v].values() for m in p.names}):
        d = defs.get(m, {})
        mean = wood if kind(m) == 'timber' else linen
        used[m] = [round(a * b, 4) for a, b in zip(d.get('color', (1, 1, 1)), mean)]
        materials[m] = material(m, used[m], d.get('rough', .9))
    report['base_colour_linear'] = used

    ground = min(a[3] for a in actors['before'].values())
    context = bpy.data.collections.new('SCHEMATIC_context')
    scene.collection.children.link(context)
    plane = bpy.data.meshes.new('SCHEMATIC_ground')
    plane.from_pydata([(-1500, -1500, 0), (1500, -1500, 0), (1500, 1500, 0), (-1500, 1500, 0)], [], [(0, 1, 2, 3)])
    plane.materials.append(material('SCHEMATIC_ground', (.36, .36, .36), .95))
    ob = bpy.data.objects.new('SCHEMATIC_ground', plane)
    centre = np.mean([a[1:3] for a in actors['before'].values()], 0)
    ob.location = (centre[0], -centre[1], ground)
    context.objects.link(ob)
    if not args.no_columns:
        report['schematic_columns'] = schematic_columns(
            actors['before'], supports['before'], context,
            material('SCHEMATIC_column', (.5, .5, .5), .95), ground)

    objects, digests = {}, {}
    for v in VERSIONS:
        group = bpy.data.collections.new(v.upper())
        scene.collection.children.link(group)
        for n in names:
            label = f'{v.upper()}_{n}'
            ob = bpy.data.objects.new(label, build_mesh(label, pieces[v][n], materials))
            place(ob, actors[v][n])
            group.objects.link(ob)
            objects[v, n] = ob
            digests[label] = piece_digest(pieces[v][n])
            if mesh_digest(ob.data) != digests[label]:
                raise RuntimeError(label + ': Blender mesh differs from the exported file')
    report['blender_meshes_equal_exported_files'] = True

    def show(version, only=None):
        for (v, n), ob in objects.items():
            ob.hide_render = ob.hide_viewport = v != version or only not in (None, n)
        bpy.context.view_layer.update()

    views = [View(f'photo_{i + 1}', c['eye_m'], c['pitch'], c['yaw'], c.get('roll', 0.), c['fov'],
                  tuple(c['viewport']), stem=c['stem']) for i, c in enumerate(cameras)]
    views.append(close_view(args, actors['before'][close], [pieces[v][close] for v in VERSIONS]))
    if args.detail_fov:
        # Same eye as the close view, turned to the rail end nearest to it.
        eye, bar = views[-1].eye, supports['before'][close].bar
        ends = world_points(np.array([bar.a, bar.b]), actors['before'][close])
        near, far = sorted(ends, key=lambda e: np.linalg.norm(e - eye))
        d = near + .12 * (far - near) - eye
        views.append(View('detail_' + close, eye, math.degrees(math.atan2(d[2], np.hypot(d[0], d[1]))),
                          math.degrees(math.atan2(d[1], d[0])), 0., args.detail_fov, views[-1].size, only=close))
    for v in views:
        v.add_camera(scene)
    # Object placement is checked through Blender's own matrices.
    bpy.context.view_layer.update()
    worst = max(np.abs(np.array([(ob.matrix_world @ Vector(p * MIRROR))[:] for p in pieces[v][n].pos[::997]]) * MIRROR
                       - world_points(pieces[v][n].pos[::997], actors[v][n])).max() for (v, n), ob in objects.items())
    report['max_actor_transform_error_m'] = float(f'{worst:.2e}')

    out.mkdir(parents=True)
    renders, checks = out / 'renders', out / 'checks'
    points = np.concatenate([world_points(p.pos[::97], actors['before'][n]) for n, p in pieces['before'].items()])
    masks = [tuple(float(x) for x in m.split(',')) for m in args.photo_mask]
    report['views'] = {}
    for i, view in enumerate(views):
        row = report['views'][view.name] = dict(
            eye_m=[round(float(x), 4) for x in view.eye], pitch=view.pitch, yaw=view.yaw, roll=view.roll,
            hfov=view.fov, size=list(view.size), shows=view.only or 'all actors', photo=view.stem,
            blender_vs_reference_projection=blender_camera_error(scene, view, points))
        edges = None
        if view.stem and args.photos_dir:
            png, row['photo_record'] = photo_record(cameras[i], args.photos_dir)
            show('before')
            edges = rail_edges(scene, view, actors['before'], supports['before'], masks)
            rgb, grey = load_image(png)
            row['photo_pixels'] = [grey.shape[1], grey.shape[0]]
            if row['photo_pixels'] != list(view.size):
                raise RuntimeError(f'{png.name}: photo size differs from its recorded viewport')
            row['timber_outline_vs_photo'] = edge_offset(grey, edges)
            checks.mkdir(exist_ok=True)
            overlay(rgb, edges, checks / f'{view.name}_timber_outline_on_game_photo.png')
        if args.checks_only:
            continue
        scene.camera = view.object
        r.resolution_x, r.resolution_y = view.size
        for v in VERSIONS:
            show(v, view.only)
            path = renders / f'{view.name}_{v}.png'
            r.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            grey = load_image(path)[1]
            if grey.shape != view.size[::-1]:
                raise RuntimeError(f'{path.name}: wrong size')
            print('RENDERED', path.name, flush=True)
            if edges is not None and v == 'before':
                row['timber_outline_vs_own_render'] = edge_offset(grey, edges)
    report['settings'] = dict(
        samples=args.samples, denoise=False, view_transform='Standard', sun_pitch_yaw=[args.sun_pitch, args.sun_yaw],
        sun_strength=args.sun_strength, sky_strength=args.sky_strength, same_for_every_image=True)

    if not args.no_blend:
        show('after')
        scene.camera = views[0].object
        r.resolution_x, r.resolution_y = views[0].size
        r.filepath = '//'
        report['blend_reopened'] = save_and_reopen(out / 'cloth_compare.blend', views, digests)

    report['inputs_unchanged'] = all(sha(watched[k]) == h for k, h in hashes.items())
    report['input_sha256'] = hashes
    (out / 'report.json').write_text(json.dumps(report, indent=1), encoding='utf-8')
    print('DONE', flush=True)


main()
