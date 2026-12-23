"""Mesh helpers for tools/people.py: shells over a body, remesh, decimate, cuts, simple lofts."""
import numpy as np, bpy, bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from mathutils import noise
import scipy.sparse as sp

UP = np.array([0.0, 0, 1])


def norm(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def tris_of(F):
    T = []
    for f in F:
        for i in range(1, len(f) - 1):
            T.append((f[0], f[i], f[i + 1]))
    return np.array(T, int)


def vnormals(V, T):
    fn = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    N = np.zeros_like(V)
    for k in range(3):
        np.add.at(N, T[:, k], fn)
    return norm(N)


def to_mesh(V, F, name="m"):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(int(i) for i in f) for f in F])
    me.update()
    return me


def from_mesh(me):
    V = np.array([v.co for v in me.vertices], float).reshape(-1, 3)
    F = [list(p.vertices) for p in me.polygons]
    return V, F


def compact(V, F):
    used = np.unique(np.concatenate([np.array(f) for f in F]))
    m = -np.ones(len(V), int)
    m[used] = np.arange(len(used))
    return V[used], [[int(m[i]) for i in f] for f in F], used


def bvh(V, F):
    return BVHTree.FromPolygons([tuple(v) for v in V], [list(map(int, f)) for f in F])


def modifier(V, F, kind, vgroup=None, **props):
    me = to_mesh(V, F)
    ob = bpy.data.objects.new("tmp", me)
    bpy.context.scene.collection.objects.link(ob)
    if vgroup is not None:
        g = ob.vertex_groups.new(name="g")
        for i, w in enumerate(vgroup):
            g.add([i], float(w), "REPLACE")
    m = ob.modifiers.new("m", kind)
    for k, v in props.items():
        setattr(m, k, v)
    if vgroup is not None:
        m.vertex_group = "g"
    dg = bpy.context.evaluated_depsgraph_get()
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    V2, F2 = from_mesh(out)
    bpy.data.objects.remove(ob)
    bpy.data.meshes.remove(me)
    bpy.data.meshes.remove(out)
    return V2, F2


def remesh(V, F, voxel):
    V2, F2 = modifier(V, F, "REMESH", mode="VOXEL", voxel_size=voxel)
    return V2, [list(t) for t in tris_of(F2)]


def decimate(V, F, ntris, protect=None, factor=1.0):
    n = len(tris_of(F))
    if n <= ntris:
        return V, [list(t) for t in tris_of(F)]
    kw = dict(decimate_type="COLLAPSE", ratio=ntris / n, use_collapse_triangulate=True)
    if protect is not None:
        kw.update(vgroup=protect, vertex_group_factor=factor, invert_vertex_group=True)
    V2, F2 = modifier(V, F, "DECIMATE", **kw)
    return V2, F2


def adjacency(n, F):
    i, j = [], []
    for f in F:
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            i += [a, b]
            j += [b, a]
    A = sp.csr_matrix((np.ones(len(i)), (i, j)), shape=(n, n))
    A.data[:] = 1
    d = np.maximum(np.asarray(A.sum(1)).ravel(), 1)
    return sp.diags(1 / d) @ A


def smooth(X, F, it, f=0.6, mask=None):
    A = adjacency(len(X), F)
    X = X.copy()
    for _ in range(it):
        d = (A @ X - X) * f
        if mask is not None:
            d *= mask[:, None] if X.ndim > 1 else mask
        X += d
    return X


def nearest_dist(tree, V):
    """Signed distance (positive outside) and outward direction of each point from a closed mesh."""
    D = np.zeros(len(V))
    N = np.zeros((len(V), 3))
    for i, v in enumerate(V):
        p, n, _, d = tree.find_nearest(Vector(v))
        o = Vector(v) - p
        s = 1.0 if o.dot(n) >= 0 else -1.0
        D[i] = s * d
        N[i] = n
    return D, N


def clearance(V, tree, gap):
    """Push points out so that each stands at least gap[i] outside the mesh."""
    V = V.copy()
    D, N = nearest_dist(tree, V)
    gap = np.broadcast_to(gap, len(V))
    bad = D < gap
    V[bad] += N[bad] * (gap[bad] - D[bad])[:, None]
    return V


def cut(V, F, co, no, near=None):
    """Bisect by the plane and drop what is on the normal's side.  near(points)->bool limits the cut."""
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V]
    for f in F:
        try:
            bm.faces.new([vs[i] for i in f])
        except ValueError:
            pass
    bm.normal_update()
    if near is None:
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    else:
        c = np.array([f.calc_center_median() for f in bm.faces])
        sel = near(c)
        faces = [f for f, s in zip(bm.faces, sel) if s]
        geom = faces + list({e for f in faces for e in f.edges}) + list({v for f in faces for v in f.verts})
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(co), plane_no=Vector(no).normalized(), clear_outer=True, dist=1e-6)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.verts.index_update()
    V2 = np.array([v.co for v in bm.verts], float)
    F2 = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return V2, F2


def keep_faces(V, F, sel):
    F2 = [f for f, s in zip(F, sel) if s]
    V2, F3, used = compact(V, F2)
    return V2, F3


def largest_shell(V, F, n=1):
    par = list(range(len(V)))
    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for f in F:
        for i in f[1:]:
            par[find(i)] = find(f[0])
    root = np.array([find(f[0]) for f in F])
    u, c = np.unique(root, return_counts=True)
    keep = set(u[np.argsort(-c)][:n].tolist())
    return keep_faces(V, F, [r in keep for r in root])


def boundary_loops(F):
    e = {}
    for f in F:
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            e[(a, b)] = True
    return [(a, b) for (a, b) in e if (b, a) not in e]


def rim(V, F, depth, inward=0.012):
    """Turn every open edge inwards so that hems, cuffs and collars have thickness."""
    edges = boundary_loops(F)
    if not edges:
        return V, F, np.arange(len(V))
    T = tris_of(F)
    N = vnormals(V, T)
    # in-plane direction pointing into the surface at each boundary vertex
    ids = sorted({i for e in edges for i in e})
    new = {i: len(V) + k for k, i in enumerate(ids)}
    A = adjacency(len(V), F)
    into = norm((A @ V - V)[ids])
    into -= N[ids] * (into * N[ids]).sum(1)[:, None]
    into = norm(into)
    depth = np.broadcast_to(depth, len(V))
    W = V[ids] - N[ids] * depth[ids][:, None] + into * inward
    V2 = np.vstack([V, W])
    F2 = list(F) + [[b, a, new[a], new[b]] for a, b in edges]
    return V2, [list(t) for t in tris_of(F2)], np.concatenate([np.arange(len(V)), ids]).astype(int)


def loft(rings, caps=True, closed=True):
    """Faces for a list of rings of equal size (each (n,3)), outward when rings go up and turn anticlockwise."""
    n = len(rings[0])
    V = np.vstack(rings)
    F = []
    for r in range(len(rings) - 1):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            F.append([r * n + i, r * n + j, (r + 1) * n + j, (r + 1) * n + i])
    if caps:
        F.append([i for i in range(n)][::-1])
        F.append([(len(rings) - 1) * n + i for i in range(n)])
    return V, F


def frame(axis, ref=(0, -1, 0)):
    a = norm(axis)
    x = norm(np.asarray(ref, float) - a * np.dot(ref, a))
    return x, np.cross(a, x), a


def ring(c, axis, rx, ry, n, ref=(0, -1, 0), power=1.0, phase=0.0):
    x, y, _ = frame(axis, ref)
    t = np.linspace(0, 2 * np.pi, n, endpoint=False) + phase
    cx, cy = np.cos(t), np.sin(t)
    cx = np.sign(cx) * np.abs(cx) ** power
    cy = np.sign(cy) * np.abs(cy) ** power
    return np.asarray(c) + np.outer(cx * rx, x) + np.outer(cy * ry, y)


def tube(path, radii, n=10, ref=(0, -1, 0), power=1.0, caps=True):
    P = np.array(path, float)
    rings = []
    for i, p in enumerate(P):
        ax = P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]
        r = radii[i]
        rx, ry = r if np.ndim(r) else (r, r)
        rings.append(ring(p, ax, rx, ry, n, ref, power))
    V, F = loft(rings, caps)
    return V, F


def join(*meshes):
    V, F, o = [], [], 0
    for v, f in meshes:
        V.append(v)
        F += [[i + o for i in face] for face in f]
        o += len(v)
    return np.vstack(V), F


def fbm(P, freq, seed=0.0, octaves=3):
    """Noise in -1..1 at each point."""
    off = Vector((seed * 7.13, seed * 3.71, seed * 9.17))
    return np.array([noise.fractal(Vector(p) * freq + off, 1.0, 2.0, octaves) for p in P])


def transfer_weights(Vsrc, Wsrc, V, F=None, it=0, k=4):
    kd = KDTree(len(Vsrc))
    for i, v in enumerate(Vsrc):
        kd.insert(v, i)
    kd.balance()
    W = np.zeros((len(V), Wsrc.shape[1]), np.float32)
    for i, v in enumerate(V):
        hits = kd.find_n(v, k)
        w = np.array([1 / (d + 0.004) for _, _, d in hits])
        W[i] = (w[:, None] * Wsrc[[j for _, j, _ in hits]]).sum(0) / w.sum()
    if F is not None and it:
        W = smooth(W, F, it, 0.6)
    return W


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def seg_dist(P, a, b):
    """Distance to segment ab and the parameter along it."""
    ab = b - a
    t = np.clip((P - a) @ ab / (ab @ ab), 0, 1)
    return np.linalg.norm(P - a - t[:, None] * ab, axis=1), t


def iso_clip(V, F, val):
    """Keep the part of a surface where val > 0, cutting the triangles so that the edge is a clean line."""
    T = tris_of(F)
    V = list(np.asarray(V, float))
    val = np.asarray(val, float)
    made = {}

    def cross(a, b):
        k = (min(a, b), max(a, b))
        if k not in made:
            t = val[a] / (val[a] - val[b])
            made[k] = len(V)
            V.append(V[a] + (V[b] - V[a]) * t)
        return made[k]

    out = []
    for tri in T:
        poly = []
        for i in range(3):
            a, b = int(tri[i]), int(tri[(i + 1) % 3])
            if val[a] > 0:
                poly.append(a)
            if (val[a] > 0) != (val[b] > 0):
                poly.append(cross(a, b))
        for i in range(1, len(poly) - 1):
            out.append([poly[0], poly[i], poly[i + 1]])
    V, F, _ = compact(np.array(V), out)
    return V, F


def longest_loop(V, F):
    """The longest open edge of a surface, as points in order."""
    nxt = dict(boundary_loops(F))
    seen, best, length = set(), [], 0.0
    for s in list(nxt):
        if s in seen:
            continue
        loop, i = [], s
        while i in nxt and i not in seen:
            seen.add(i)
            loop.append(i)
            i = nxt[i]
        l = sum(np.linalg.norm(V[a] - V[b]) for a, b in zip(loop, loop[1:]))
        if l > length:
            best, length = loop, l
    return V[best]


def resample(P, n):
    """n points evenly spaced round a closed line, gently smoothed."""
    Q = np.vstack([P, P[:1]])
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
    s = np.linspace(0, d[-1], n, endpoint=False)
    R = np.stack([np.interp(s, d, Q[:, k]) for k in range(3)], 1)
    for _ in range(2):
        R = (np.roll(R, 1, 0) + 2 * R + np.roll(R, -1, 0)) / 4
    return R


def closed_tube(P, radius, n=5):
    """A round edge along a closed line."""
    m = len(P)
    rings = []
    for i in range(m):
        t = norm(P[(i + 1) % m] - P[i - 1])
        x = norm(np.cross(t, UP if abs(t[2]) < 0.9 else np.array([1.0, 0, 0])))
        y = np.cross(t, x)
        rings.append(np.array([P[i] + (x * np.cos(a) + y * np.sin(a)) * radius for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]))
    V, F = loft(rings + [rings[0]], False)
    mid = V[F[0]].mean(0) - P[:2].mean(0)
    if np.dot(np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]]), mid) < 0:
        F = [f[::-1] for f in F]
    return V, F
