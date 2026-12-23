"""Atlas UVs and texture baking.  Each low-poly part carries the high-poly surface it came from and a
shader written in world space, so UV seams never show."""
import os
import numpy as np, bpy, bmesh
from mathutils import Vector
from PIL import Image
from scipy.ndimage import distance_transform_edt
import people_geo as G
import people_mh as MH


# ---------------------------------------------------------------- noise and tiling textures (numpy)
def _hash(i, j, k, seed):
    h = (i * 374761393 + j * 668265263 + k * 1440662683 + seed * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return (h ^ (h >> 16)).astype(np.float64) / 0xFFFFFFFF


def vnoise(P, freq, seed=0):
    """Value noise 0..1; freq may be a 3-vector to stretch it."""
    Q = P * freq
    I = np.floor(Q).astype(np.int64)
    f = Q - I
    f = f * f * (3 - 2 * f)
    out = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (f[:, 0] if dx else 1 - f[:, 0]) * (f[:, 1] if dy else 1 - f[:, 1]) * (f[:, 2] if dz else 1 - f[:, 2])
                out = out + w * _hash(I[:, 0] + dx, I[:, 1] + dy, I[:, 2] + dz, seed)
    return out


def fbm(P, freq, seed=0, oct=3):
    s, a, t = 0, 1.0, 0
    for o in range(oct):
        s = s + a * vnoise(P, np.asarray(freq) * 2 ** o, seed + 17 * o)
        t += a
        a *= 0.55
    return s / t


_tex = {}


def load(path):
    if path not in _tex:
        _tex[path] = np.asarray(Image.open(path).convert("RGBA"), np.float32) / 255
    return _tex[path]


def sample(img, u, v, wrap=True):
    """Bilinear; u right, v up."""
    h, w = img.shape[:2]
    x = u * w - 0.5
    y = (1 - v) * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    if wrap:
        xs, ys = [x0 % w, (x0 + 1) % w], [y0 % h, (y0 + 1) % h]
    else:
        xs, ys = [np.clip(x0, 0, w - 1), np.clip(x0 + 1, 0, w - 1)], [np.clip(y0, 0, h - 1), np.clip(y0 + 1, 0, h - 1)]
    return ((img[ys[0], xs[0]] * (1 - fx) + img[ys[0], xs[1]] * fx) * (1 - fy)
            + (img[ys[1], xs[0]] * (1 - fx) + img[ys[1], xs[1]] * fx) * fy)


def triplanar(name, P, N, tile, rot=0.0):
    """Returns (luminance relative to the texture's mean, world-space normal offset) of a Poly Haven cloth."""
    d = load(os.path.join(MH.PH, name + "_diff.jpg"))
    n = load(os.path.join(MH.PH, name + "_nor.jpg"))
    lum = d[..., :3] @ np.array([0.3, 0.59, 0.11])
    mean = lum.mean()
    img = np.dstack([lum, n[..., 0], n[..., 1]])
    W = np.abs(N) ** 4
    W /= W.sum(1, keepdims=True)
    L = np.zeros(len(P))
    O = np.zeros((len(P), 3))
    axes = [(np.array([0, 1.0, 0]), np.array([0, 0, 1.0])),
            (np.array([1.0, 0, 0]), np.array([0, 0, 1.0])),
            (np.array([1.0, 0, 0]), np.array([0, 1.0, 0]))]
    c, s = np.cos(rot), np.sin(rot)
    for k, (a, b) in enumerate(axes):
        a, b = a * c + b * s, b * c - a * s
        m = W[:, k] > 0.01
        x = sample(img, P[m] @ a / tile, P[m] @ b / tile)
        L[m] += W[m, k] * x[:, 0]
        O[m] += W[m, k][:, None] * ((x[:, 1:2] * 2 - 1) * a + (x[:, 2:3] * 2 - 1) * b)
    return L / mean, O


# ---------------------------------------------------------------- UVs
def unwrap(parts, size, margin_px=6):
    """Smart-project every part, give each the texel density it asks for, and pack them into one square."""
    objs = []
    for p in parts:
        me = G.to_mesh(p.V, p.F, p.name)
        ob = bpy.data.objects.new(p.name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.uv_layers.new(name="UVMap")
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=np.radians(p.uv_angle), island_margin=0.0, correct_aspect=False)
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = np.array([d.uv for d in me.uv_layers[0].data], float)
        a3, a2 = 0.0, 0.0
        for poly in me.polygons:
            a3 += poly.area
            q = uv[list(poly.loop_indices)]
            a2 += 0.5 * abs(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1)))
        k = p.density * np.sqrt(a3 / max(a2, 1e-9))
        for d, q in zip(me.uv_layers[0].data, uv * k):
            d.uv = q
        objs.append(ob)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=margin_px / size / 2,
                            shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    for p, o in zip(parts, objs):
        me = o.data
        p.UV = [np.array([me.uv_layers[0].data[i].uv for i in poly.loop_indices], float) for poly in me.polygons]
        bpy.data.objects.remove(o)


# ---------------------------------------------------------------- baking
def raster(T_uv, size):
    """Texel centres covered by each UV triangle: (tri, px, py, barycentrics).  Edges are grown a little."""
    out_t, out_x, out_y, out_b = [], [], [], []
    for t, uv in enumerate(T_uv):
        q = uv * size
        lo = np.floor(q.min(0) - 1).astype(int)
        hi = np.ceil(q.max(0) + 1).astype(int)
        xs, ys = np.meshgrid(np.arange(max(lo[0], 0), min(hi[0], size)), np.arange(max(lo[1], 0), min(hi[1], size)))
        x, y = xs.ravel() + 0.5, ys.ravel() + 0.5
        a, b, c = q
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9:
            continue
        w0 = ((b[1] - c[1]) * (x - c[0]) + (c[0] - b[0]) * (y - c[1])) / den
        w1 = ((c[1] - a[1]) * (x - c[0]) + (a[0] - c[0]) * (y - c[1])) / den
        w = np.stack([w0, w1, 1 - w0 - w1], 1)
        # distance outside each edge in texels
        ea = abs(den) / np.array([np.linalg.norm(c - b), np.linalg.norm(a - c), np.linalg.norm(b - a)]).clip(1e-6)
        inside = (w * ea > -0.8).all(1)
        if not inside.any():
            continue
        out_t.append(np.full(inside.sum(), t))
        out_x.append(x[inside].astype(int))
        out_y.append(y[inside].astype(int))
        out_b.append(w[inside])
    t, x, y, b = map(np.concatenate, (out_t, out_x, out_y, out_b))
    # one owner per texel: prefer the triangle it is most inside
    key = y * size + x
    order = np.lexsort((-b.min(1), key))
    _, first = np.unique(key[order], return_index=True)
    s = order[first]
    return t[s], x[s], y[s], b[s]


class High:
    """The detailed surface a part is baked from: triangles, smooth normals, occlusion and per-corner extras."""
    def __init__(self, V, T, uv=None):
        self.V, self.T = V, np.asarray(T)
        self.N = G.vnormals(V, self.T)
        self.tree = G.bvh(V, self.T)
        self.uv = uv              # (ntri, 3, 2) source texture coordinates, or None
        self.ao = np.ones(len(V))

    def lookup(self, P):
        n = len(P)
        idx = np.zeros(n, int)
        Q = np.zeros((n, 3))
        fn = self.tree.find_nearest
        for i, p in enumerate(P.tolist()):
            loc, _, j, _ = fn(p)
            idx[i] = j
            Q[i] = loc
        t = self.T[idx]
        a, b, c = self.V[t[:, 0]], self.V[t[:, 1]], self.V[t[:, 2]]
        v0, v1, v2 = b - a, c - a, Q - a
        d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
        d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
        den = np.maximum(d00 * d11 - d01 * d01, 1e-20)
        w1 = (d11 * d20 - d01 * d21) / den
        w2 = (d00 * d21 - d01 * d20) / den
        w = np.clip(np.stack([1 - w1 - w2, w1, w2], 1), 0, 1)
        w /= w.sum(1, keepdims=True)
        N = G.norm((self.N[t] * w[..., None]).sum(1))
        ao = (self.ao[t] * w).sum(1)
        uv = (self.uv[idx] * w[..., None]).sum(1) if self.uv is not None else None
        return Q, N, ao, uv


def occlusion(highs, extra_tree_mesh, rays=32, dist=0.35):
    """Vertex ambient occlusion of every high mesh against the whole person."""
    tree = G.bvh(*extra_tree_mesh)
    rng = np.random.default_rng(3)
    d = G.norm(rng.normal(size=(rays, 3)))
    cast = tree.ray_cast
    for h in highs:
        out = np.ones(len(h.V))
        for i in range(len(h.V)):
            n = h.N[i]
            o = Vector(h.V[i] + n * 0.004)
            dd = d + n                      # cosine weighted around the normal
            dd /= np.linalg.norm(dd, axis=1, keepdims=True) + 1e-9
            occ = 0.0
            for r in dd.tolist():
                hit = cast(o, r, dist)
                if hit[0] is not None:
                    occ += 1.0 - 0.6 * hit[3] / dist
            out[i] = 1 - occ / rays
        h.ao = out


def bake(parts, size, albedo_path, normal_path):
    alb = np.zeros((size, size, 3), np.float32)
    nrm = np.zeros((size, size, 3), np.float32)
    nrm[:] = (0.5, 0.5, 1)
    done = np.zeros((size, size), bool)
    for p in parts:
        T, TUV, loopN, tang, bit = [], [], [], [], []
        VN = G.vnormals(p.V, G.tris_of(p.F))
        for f, uv in zip(p.F, p.UV):
            for i in range(1, len(f) - 1):
                T.append((f[0], f[i], f[i + 1]))
                TUV.append(uv[[0, i, i + 1]])
        T, TUV = np.array(T), np.array(TUV)
        P0, P1, P2 = p.V[T[:, 0]], p.V[T[:, 1]], p.V[T[:, 2]]
        d1, d2 = TUV[:, 1] - TUV[:, 0], TUV[:, 2] - TUV[:, 0]
        r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
        r = np.where(np.abs(r) < 1e-12, 1e-12, r)
        Tg = ((P1 - P0) * d2[:, 1:2] - (P2 - P0) * d1[:, 1:2]) / r[:, None]
        Bt = ((P2 - P0) * d1[:, 0:1] - (P1 - P0) * d2[:, 0:1]) / r[:, None]
        t, x, y, b = raster(TUV, size)
        free = ~done[y, x]
        t, x, y, b = t[free], x[free], y[free], b[free]
        done[y, x] = True
        P = (p.V[T[t]] * b[..., None]).sum(1)
        N = G.norm((VN[T[t]] * b[..., None]).sum(1))
        Q, Nh, ao, suv = p.high.lookup(P)
        col, offset = p.shader(Q, Nh, ao, suv)
        nw = G.norm(Nh + offset)
        tx = Tg[t] - N * (Tg[t] * N).sum(1)[:, None]
        tx = G.norm(tx)
        ty = np.cross(N, tx)
        ty *= np.where((ty * Bt[t]).sum(1) < 0, -1.0, 1.0)[:, None]
        nt = np.stack([(nw * tx).sum(1), (nw * ty).sum(1), np.maximum((nw * N).sum(1), 0.15)], 1)
        nt = G.norm(nt)
        alb[y, x] = np.clip(col, 0, 1)
        nrm[y, x] = nt * 0.5 + 0.5
    # spread the islands' colours into the gaps
    ix = distance_transform_edt(~done, return_distances=False, return_indices=True)
    alb, nrm = alb[ix[0], ix[1]], nrm[ix[0], ix[1]]
    Image.fromarray((alb[::-1] * 255 + 0.5).astype(np.uint8)).save(albedo_path, quality=93)
    Image.fromarray((nrm[::-1] * 255 + 0.5).astype(np.uint8)).save(normal_path, quality=95, subsampling=0)
    return done.mean()


def bake_alpha(parts, size, path):
    """The same baking for the hair layer: shaders return RGBA."""
    out = np.zeros((size, size, 4), np.float32)
    done = np.zeros((size, size), bool)
    for p in parts:
        T, TUV = [], []
        for f, uv in zip(p.F, p.UV):
            for i in range(1, len(f) - 1):
                T.append((f[0], f[i], f[i + 1]))
                TUV.append(uv[[0, i, i + 1]])
        T, TUV = np.array(T), np.array(TUV)
        t, x, y, b = raster(TUV, size)
        free = ~done[y, x]
        t, x, y, b = t[free], x[free], y[free], b[free]
        done[y, x] = True
        P = (p.V[T[t]] * b[..., None]).sum(1)
        Q, Nh, ao, suv = p.high.lookup(P)
        out[y, x] = np.clip(p.shader(Q, Nh, ao, suv), 0, 1)
    ix = distance_transform_edt(~done, return_distances=False, return_indices=True)
    out = out[ix[0], ix[1]]
    Image.fromarray((out[::-1] * 255 + 0.5).astype(np.uint8), "RGBA").save(path, optimize=False)
