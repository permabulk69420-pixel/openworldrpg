"""Everything a person wears and shows: skin, eyes, hands, garments, hair and gear, each as a low-poly
mesh with the detailed surface and the world-space shader its textures are baked from."""
import os
import numpy as np, bpy, bmesh
from mathutils import Vector
from scipy.ndimage import maximum_filter
import people_mh as MH
import people_geo as G
import people_bake as B
import people_anim as A

norm, sstep = G.norm, G.sstep
DIRT = np.array([0.23, 0.18, 0.12])


class Part:
    def __init__(self, name, V, F, high, shader, W, density=1.0, mat=0, uv_angle=66):
        self.name, self.V, self.high, self.shader, self.W = name, V, high, shader, W
        self.F = [list(map(int, f)) for f in F]
        self.density, self.mat, self.uv_angle = density, mat, uv_angle


def high_of(V, F):
    return B.High(V, G.tris_of(F))


def subdivide(V, F, cuts=1):
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in V]
    for f in F:
        bm.faces.new([vs[i] for i in f])
    bm.normal_update()
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True, smooth=0.6)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.verts.index_update()
    V2 = np.array([v.co for v in bm.verts])
    F2 = [[v.index for v in f.verts] for f in bm.faces]
    bm.free()
    return V2, F2


class Person:
    def __init__(self, base, name, height, gender, age, muscle=0.5, weight=0.5, details=(),
                 skin="middleage_caucasian_male", size=2048):
        self.base, self.name, self.size = base, name, size
        b = self.body = MH.Body(base, height, gender=gender, age=age, muscle=muscle, weight=weight, details=details)
        self.parts, self.grips, self.clips = [], {}, {}
        self.female = gender < 0.5
        V = self.V = b.V
        faces = [i for i, g in enumerate(base.G) if g == "body"]
        self.F = [base.F[i] for i in faces]
        T, TUV = [], []
        for i in faces:
            f, ft = base.F[i], base.FT[i]
            for k in range(1, len(f) - 1):
                T.append((f[0], f[k], f[k + 1]))
                TUV.append([base.VT[ft[0]], base.VT[ft[k]], base.VT[ft[k + 1]]])
        self.T, self.TUV = np.array(T), np.array(TUV)
        self.N = G.vnormals(V, self.T)
        self.skin_tex = os.path.join(MH.SYS, "skins", skin,
                                     [f for f in os.listdir(os.path.join(MH.SYS, "skins", skin)) if f.endswith(".png")][0])
        self.J = dict(b.head)
        self.tree = G.bvh(V, self.T)
        # face landmarks
        ev, evt, ef, eft = b.asset("eyes", "high-poly")
        self.eyes = []
        for sg in (1, -1):
            e = ev[np.sign(ev[:, 0]) == sg]
            mn, mx = e.min(0), e.max(0)
            r = (mx[0] - mn[0] + mx[2] - mn[2]) / 4
            self.eyes.append((np.array([(mn[0] + mx[0]) / 2, mn[1] + r, (mn[2] + mx[2]) / 2]), r))
        self.eye_z = self.eyes[0][0][2]
        v = V[:base.NBODY]
        uv = np.zeros((len(V), 2))
        for t, tu in zip(self.T, self.TUV):
            uv[t] = tu
        lipm = B.load(os.path.join(MH.MPFB, "textures/mpfb_lips.jpg"))
        lip = v[(B.sample(lipm, uv[:base.NBODY, 0], uv[:base.NBODY, 1])[:, 0] > 0.5) & (v[:, 2] > self.J["neck_01"][2])]
        mouth = lip.mean(0)
        self.mouth = np.array([0, lip[:, 1].min(), mouth[2]])
        ch = v[(abs(v[:, 0]) < 0.012) & (v[:, 1] < self.mouth[1] + 0.028) & (v[:, 2] < mouth[2]) & (v[:, 2] > mouth[2] - 0.09)]
        self.chin_z = ch[:, 2].min()
        self.top = v[:, 2].max()
        # a calm face: heavy upper lids, the lips together
        m = self.mouth
        for c, r in self.eyes:
            d = np.linalg.norm(V - c, axis=1)
            lid = sstep(r * 1.75, r * 1.05, d) * sstep(-0.0005, 0.0035, V[:, 2] - c[2]) * (V[:, 1] < c[1])
            low = sstep(r * 1.5, r * 1.05, d) * sstep(-0.001, -0.004, V[:, 2] - c[2]) * (V[:, 1] < c[1])
            V[:, 2] += -0.0031 * lid + 0.0006 * low
            moved = lid + low > 0.01                        # the lids stay on the ball
            d2 = np.linalg.norm(V - c, axis=1)
            V[moved] = c + (V[moved] - c) * (np.maximum(d2, d)[moved] / np.maximum(d2[moved], 1e-6))[:, None]
        near = sstep(0.028, 0.018, np.abs(V[:, 0])) * sstep(0.01, 0.004, np.abs(V[:, 2] - m[2])) * sstep(m[1] + 0.018, m[1] + 0.012, V[:, 1])
        near[base.NBODY:] = 0
        lower = near * (V[:, 2] < m[2] - 0.0004)
        V[:, 2] += 0.0009 * lower - (V[:, 2] - m[2]) * 0.45 * near
        V[:, 1] -= 0.0022 * lower
        self._face_bones()
        self.neck = self.J["neck_01"]
        self.head_j = self.J["head"]
        self.cy = self.J["pelvis"][1]

    def _face_bones(self):
        """An eyeball bone and an upper lid bone for each eye, so that a face can look and blink."""
        b, V = self.body, self.V
        W = np.hstack([b.W, np.zeros((len(b.W), 4), np.float32)])
        n = len(b.bones)
        b.bones = b.bones + ["eye_l", "eye_r", "lid_l", "lid_r"]
        for i, (s, (c, r)) in enumerate(zip("lr", self.eyes)):
            for k, name in enumerate(("eye_" + s, "lid_" + s)):
                b.parent[name] = "head"
                b.head[name] = c.copy()
                b.tail[name] = c + [0, -0.025, 0.004 * k]
                self.J[name] = c.copy()
            d = np.linalg.norm(V - c, axis=1)
            w = sstep(r * 1.9, r * 1.2, d) * sstep(-0.0022, 0.0004, V[:, 2] - c[2]) * sstep(0.017, 0.009, V[:, 2] - c[2])
            w *= sstep(r * 1.12, r * 0.7, np.abs(V[:, 0] - c[0])) * (V[:, 1] < c[1] - r * 0.3)
            w[self.base.NBODY:] = 0
            col = n + 2 + i
            W *= (1 - w)[:, None].astype(np.float32)
            W[:, col] += w.astype(np.float32)
        b.W = W

    # ------------------------------------------------------------ helpers
    def add(self, *a, **k):
        p = Part(*a, **k)
        self.parts.append(p)
        return p

    def weights(self, V, F=None, it=0):
        return G.transfer_weights(self.V[:self.base.NBODY], self.body.W[:self.base.NBODY], V, F, it)

    def rigid(self, n, bone):
        W = np.zeros((n, len(self.body.bones)), np.float32)
        W[:, self.body.bones.index(bone)] = 1
        return W

    def body_faces(self, sel):
        """Faces of the base mesh whose vertices all satisfy sel (mask over vertices)."""
        return [f for f in self.F if all(sel[i] for i in f)]

    # ------------------------------------------------------------ skin
    def face_masks(self, P):
        """How thickly the beard grows (0..1) at points of the face: along the jaw, thinning to the
        cheeks and sideburns, nothing on the underside."""
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        m = self.mouth
        out = np.zeros(len(P))
        sel = np.where((z > self.chin_z - 0.025) & (z < self.eye_z) & (y < m[1] + 0.12) & (np.abs(x) < 0.09))[0]
        if not len(sel):
            return out
        x, y, z, Q = x[sel], y[sel], z[sel], P[sel]
        dy = y - m[1]
        rag = (B.vnoise(Q, 130, 41) - 0.5) * 0.009 + (B.vnoise(Q, 380, 42) - 0.5) * 0.004
        top = m[2] + np.interp(dy, [0, 0.012, 0.035, 0.06, 0.085, 0.1, 0.115], [0.018, 0.012, 0.000, 0.004, 0.020, 0.046, 0.05])
        jaw = self.chin_z + np.interp(dy, [0, 0.03, 0.06, 0.085, 0.105], [-0.001, 0.001, 0.010, 0.023, 0.04])
        b = sstep(0.011, -0.012, z - top + rag) * sstep(-0.009, 0.007, z - jaw + rag * 0.5)
        nz = np.array([self.tree.find_nearest(Vector(q))[1][2] for q in Q])
        b *= sstep(-0.92, -0.55, nz)
        b *= sstep(0.110, 0.088, dy) * (1 - 0.45 * sstep(0.07, 0.1, dy))
        lips = np.sqrt((x / 0.029) ** 2 + ((z - m[2] + 0.002) / 0.0115) ** 2)
        b *= sstep(0.85, 1.3, lips)
        out[sel] = b
        return out

    def scalp_mask(self, P, front=0.068, temple=0.045, back=-0.05):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        c = np.array([0, self.head_j[1] - 0.005])
        th = np.abs(np.arctan2(x, -(y - c[1])))             # 0 front, pi back
        line = np.interp(th, [0, 0.6, 0.95, 1.25, 1.5, 1.75, 2.3, np.pi],
                         [front, front + 0.004, temple, -0.002, 0.028, 0.01, back + 0.01, back])
        return sstep(-0.012, 0.01, z - (self.eye_z + line) + (B.vnoise(P, 140, 43) - 0.5) * 0.009)

    def brow_image(self, which):
        v, vt, f, ft = self.body.asset("eyebrows", which)
        d = os.path.join(MH.SYS, "eyebrows", which)
        tex = B.load(os.path.join(d, [n for n in os.listdir(d) if n.endswith(".png")][0]))
        S = 512
        img = np.zeros((S, S))
        z0 = self.eye_z - 0.08
        for fc, fu in zip(f, ft):
            for k in range(1, len(fc) - 1):
                idx = [fc[0], fc[k], fc[k + 1]]
                uv = vt[[fu[0], fu[k], fu[k + 1]]]
                q = np.stack([(v[idx, 0] + 0.1) / 0.2, (v[idx, 2] - z0) / 0.2], 1)
                t, x, y, bar = B.raster(q[None], S)
                a = B.sample(tex, *(bar @ uv).T)[:, 3]
                img[y, x] = np.maximum(img[y, x], a)
        if not self.female:                                     # a man's brows are heavier
            img = 0.5 * (img + maximum_filter(img, size=(5, 3)))
        return img[::-1].copy(), z0

    def creases(self, P):
        """Where an older face folds: brow furrows, forehead lines, crow's feet, nose to mouth."""
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        ax = np.abs(x)
        e, m = self.eye_z, self.mouth
        out = np.zeros(len(P))
        front = y < self.eyes[0][0][1] + 0.035
        wob = (B.vnoise(P, 90, 31) - 0.5) * 0.004
        for h, w in ((0.036, 0.040), (0.047, 0.045), (0.057, 0.030)):
            out = np.maximum(out, sstep(0.0019, 0.0, np.abs(z - e - h - wob + x * x * 1.5)) * sstep(w, w - 0.02, ax))
        for sx in (0.007, -0.008):
            out = np.maximum(out, sstep(0.0018, 0.0, np.abs(x - sx - (z - e) * 0.12 * np.sign(sx))) * sstep(0.017, 0.008, np.abs(z - e - 0.017)) * 0.7)
        outer = np.abs(self.eyes[0][0][0]) + 0.019
        for slope in (0.45, 0.0, -0.5):
            d = np.abs((z - e + 0.002) - (ax - outer) * slope + wob * 0.5)
            out = np.maximum(out, sstep(0.0014, 0.0, d) * sstep(outer - 0.003, outer + 0.003, ax) * sstep(outer + 0.02, outer + 0.008, ax) * 0.8)
        a = np.stack([np.full(len(P), 0.021), z], 1)
        line = 0.019 + (m[2] + 0.032 - z) * 0.42
        fold = sstep(0.0035, 0.0, np.abs(ax - line - wob * 0.5)) * sstep(m[2] - 0.012, m[2] + 0.004, z) * sstep(m[2] + 0.04, m[2] + 0.026, z)
        out = np.maximum(out, fold)
        for side in (1, -1):                                     # bags under the eyes
            c = self.eyes[0][0] if side > 0 else self.eyes[1][0]
            d = np.abs(np.hypot(x - c[0], (z - c[2]) * 1.35) - 0.0185)
            out = np.maximum(out, sstep(0.0022, 0.0, d) * (z < c[2] - 0.008) * 0.7)
        return out * front

    def skin_shader(self, tone=(1.0, 0.92, 0.86), stubble=0.0, hair_col=(0.14, 0.11, 0.09), brow=None,
                    brow_col=(0.16, 0.12, 0.09), scalp=None, grime=0.5, aged=None, lines=0.0):
        tex = B.load(self.skin_tex)
        if aged:                                                # mix in an older skin for its creases
            d = os.path.join(MH.SYS, "skins", aged[0])
            old = B.load(os.path.join(d, [n for n in os.listdir(d) if n.endswith(".png")][0]))
            tex = tex * (1 - aged[1]) + old * aged[1]
        lipm = B.load(os.path.join(MH.MPFB, "textures/mpfb_lips.jpg"))
        brows = self.brow_image(brow) if brow else None

        def f(P, N, ao, uv):
            col = B.sample(tex, uv[:, 0], uv[:, 1])[:, :3] * np.array(tone)
            x, y, z = P[:, 0], P[:, 1], P[:, 2]
            head = z > self.neck[2] - 0.05
            # weathering: uneven ruddiness, freckled blotches
            n1 = B.fbm(P, 45, 5)
            col *= 1 + (n1 - 0.5)[:, None] * np.array([0.10, 0.17, 0.18])
            spots = sstep(0.72, 0.86, B.vnoise(P, 420, 9))
            col *= 1 - (spots * 0.10)[:, None]
            lip = B.sample(lipm, uv[:, 0], uv[:, 1])[:, 0] * head
            col = col * (1 - lip[:, None] * 0.22) + lip[:, None] * 0.22 * np.array([0.55, 0.28, 0.25])
            inside = np.linalg.norm((P - self.mouth) * [0.55, 0.6, 1], axis=1)
            seam = sstep(0.0019, 0.0004, np.abs(z - self.mouth[2] + 0.0004)) * sstep(0.015, 0.009, inside) * head
            col += (np.array([0.32, 0.17, 0.13]) - col) * (seam * 0.7)[:, None]
            ao = np.where((inside < 0.016) & (np.abs(z - self.mouth[2]) < 0.006), np.maximum(ao, 0.72), ao)
            if lines:
                col *= 1 - (self.creases(P) * head * lines * 0.17)[:, None]
            if stubble:
                s = sstep(0.0, 0.55, self.face_masks(P)) * head
                dots = sstep(0.45, 0.75, B.vnoise(P, 1300, 3))
                salt = sstep(0.70, 0.80, B.vnoise(P, 1000, 13))
                col += (np.array(hair_col) - col) * (s * np.clip((0.36 + 0.26 * dots) * stubble, 0, 0.82))[:, None]
                col += (np.array([0.55, 0.50, 0.45]) - col) * (s * salt * 0.35 * min(stubble, 1))[:, None]
            if scalp is not None:
                s = scalp(P) * head
                dots = 0.6 + 0.4 * B.vnoise(P, (700, 700, 250), 4)
                col += (np.array(hair_col) - col) * (s * dots * 0.9)[:, None]
            if brows:
                img, z0 = brows
                a = B.sample(np.dstack([img] * 4), (x + 0.1) / 0.2, (z - z0) / 0.2, False)[:, 0]
                a *= (y < self.eyes[0][0][1] + 0.01) & head
                strands = 0.65 + 0.7 * B.vnoise(P, (500, 500, 1400), 12)
                col += (np.array(brow_col) - col) * np.clip(a * strands * 1.15, 0, 0.92)[:, None]
            for c, r in self.eyes:                              # lid rims and the lash line
                d = np.linalg.norm(P - c, axis=1)
                front = (y < c[1] - r * 0.35) & head
                edge = sstep(0.0038, 0.0006, d - r) * front
                upper = np.where(z > c[2], 0.9, 0.38)
                col += (np.array([0.11, 0.075, 0.06]) - col) * (edge * upper)[:, None]
                socket = sstep(0.016, 0.0, d - r) * front
                col *= 1 - (socket * 0.10)[:, None]
            g = sstep(0.55, 0.8, B.fbm(P, 22, 8)) * grime
            col += (DIRT - col) * (g * 0.35)[:, None]
            col *= (0.42 + 0.58 * ao)[:, None]
            e = 0.0006
            h = lambda Q: B.fbm(Q, 380, 2, 2) * 0.00045 + B.fbm(Q, 110, 6, 2) * 0.0004 - self.creases(Q) * lines * 0.0009
            h0 = h(P)
            grad = np.stack([(h(P + np.eye(3)[k] * e) - h0) / e for k in range(3)], 1)
            grad -= N * (grad * N).sum(1)[:, None]
            return col, -grad * 0.8
        return f

    def head_part(self, shader, ntri=3000, drop=None, low=0.02):
        V, base = self.V, self.base
        c = np.zeros(len(V), bool)
        c[:base.NBODY] = True
        sel = c & (V[:, 2] > self.neck[2] - low) & (np.abs(V[:, 0]) < 0.135)
        F = self.body_faces(sel)
        keep = set(map(tuple, F))
        mask = np.array([all(sel[i] for i in t) for t in self.T])
        high = B.High(*G.compact(V, list(self.T[mask]))[:2], uv=self.TUV[mask])
        # drop what can never be seen (inside the mouth, nostrils, behind the eyeballs)
        eye_tree_v, eye_tree_f = [], []
        for cc, r in self.eyes:
            vv, ff = G.loft([G.ring(cc + [0, 0, dz], (0, 0, 1), np.sqrt(max(r * r - dz * dz, 1e-8)),
                                    np.sqrt(max(r * r - dz * dz, 1e-8)), 12) for dz in np.linspace(-r * .9, r * .9, 7)])
            eye_tree_v.append((vv, ff))
        tree = G.bvh(*G.join((V, list(self.T)), *eye_tree_v))
        rng = np.random.default_rng(1)
        d = G.norm(rng.normal(size=(40, 3)))
        vis = []
        for f in F:
            p = V[f].mean(0)
            if np.linalg.norm((p - self.mouth) * [0.6, 1, 1]) < 0.017:
                vis.append(True)
                continue
            if abs(p[0]) > 0.045 or p[1] > self.eyes[0][0][1] + 0.05 or p[2] < self.chin_z:
                vis.append(True)
                continue
            n = G.norm(self.N[f].sum(0))
            o = Vector(p + n * 0.0006)
            open_ = 0
            for r in d:
                if np.dot(r, n) < 0:
                    r = -r
                if tree.ray_cast(o, Vector(r), 0.3)[0] is None:
                    open_ += 1
                    if open_ > 1:
                        break
            vis.append(open_ > 0)
        Vl, Fl = G.keep_faces(V, F, vis)
        if drop is not None:
            cent = np.array([Vl[f].mean(0) for f in Fl])
            Vl, Fl = G.keep_faces(Vl, Fl, ~drop(cent))
        # protect the face: weight 1 = keep
        w = np.full(len(Vl), 0.12)
        front = (Vl[:, 1] < self.head_j[1] - 0.02) & (Vl[:, 2] > self.chin_z - 0.02) & (Vl[:, 2] < self.eye_z + 0.04)
        w[front] = 0.55
        for cc, r in self.eyes:
            d = np.linalg.norm(Vl - cc, axis=1)
            w[d < 0.027] = np.maximum(w[d < 0.027], 0.8)
            w[d < 0.020] = 0.95
        w[np.linalg.norm((Vl - self.mouth) * [0.6, 1, 1], axis=1) < 0.022] = 0.93
        ears = (np.abs(Vl[:, 0]) > 0.066) & (Vl[:, 2] > self.eye_z - 0.055) & (Vl[:, 2] < self.eye_z + 0.03)
        w[ears] = 0.6
        w[(np.abs(Vl[:, 0]) < 0.022) & (Vl[:, 1] < self.mouth[1] + 0.012) & (Vl[:, 2] > self.mouth[2]) & (Vl[:, 2] < self.eye_z)] = 0.9
        Vl, Fl = G.decimate(Vl, Fl, ntri, protect=w, factor=6.0)
        # a dark card behind the lips, so that a parted mouth never shows the sky
        m = self.mouth
        cv = np.array([m + [x, 0.023, z] for x, z in ((-0.019, -0.011), (0.019, -0.011), (0.019, 0.011), (-0.019, 0.011))])
        cf = [[0, 1, 2], [0, 2, 3]]
        dark = lambda P, N, ao, uv: (np.tile([0.09, 0.04, 0.035], (len(P), 1)), np.zeros_like(P))
        self.add("mouthcard", cv, cf, high_of(cv, cf), dark, self.rigid(4, "head"), density=0.5)
        return self.add("head", Vl, Fl, high, shader, self.weights(Vl), density=1.75, uv_angle=75)

    def eye_parts(self, iris=(0.30, 0.22, 0.14)):
        for i, (c, r) in enumerate(self.eyes):
            sg = 1 if i == 0 else -1
            gaze = norm([-sg * 0.035, -1, -0.03])
            x, y, a = G.frame(gaze, (1, 0, 0))
            rings = []
            for th in np.radians([94, 66, 40, 20, 7]):
                rings.append(G.ring(c + a * r * np.cos(th), a, r * np.sin(th), r * np.sin(th), 10, x))
            Vv, Ff = G.loft(rings, False)
            Ff = Ff + [[40 + k for k in range(10)]]
            Vv = np.asarray(Vv)
            if np.dot(np.cross(Vv[Ff[-1][1]] - Vv[Ff[-1][0]], Vv[Ff[-1][2]] - Vv[Ff[-1][0]]), a) < 0:
                Ff = [f[::-1] for f in Ff]

            def shader(P, N, ao, uv, c=c, r=r, gaze=gaze, iris=iris):
                xr = norm(np.cross(gaze, (0, 0, 1)))
                if xr[0] < 0:
                    xr = -xr
                zr = np.array([0, 0, 1.0])
                d = P - c
                u, w = d @ xr, d @ zr
                rad = np.sqrt(u * u + w * w)
                col = np.tile(np.array([0.54, 0.47, 0.43]), (len(P), 1))
                col += (np.array([0.55, 0.34, 0.30]) - col) * sstep(0.0065, 0.012, np.abs(u))[:, None]
                ang = np.arctan2(w, u)
                fib = B.vnoise(np.stack([ang * 9, rad * 500, ang * 0], 1), 1.0, 2)
                ir = np.array(iris) * (0.65 + 0.8 * fib)[:, None] * (1.25 - 0.45 * sstep(0.003, 0.0058, rad))[:, None]
                col += (ir - col) * sstep(0.0064, 0.0056, rad)[:, None]
                col *= 1 - 0.45 * (sstep(0.0047, 0.0058, rad) * sstep(0.0068, 0.0058, rad))[:, None]
                col += (np.array([0.025, 0.02, 0.018]) - col) * sstep(0.0027, 0.0021, rad)[:, None]
                col *= (1 - 0.52 * sstep(-0.001, 0.0058, w))[:, None]        # shade of the upper lid
                glint = sstep(0.00145, 0.0008, np.hypot(u - 0.0019, w - 0.0012))
                col += (1 - col) * (glint * 0.95)[:, None]
                col += (1 - col) * (sstep(0.0008, 0.0003, np.hypot(u + 0.002, w + 0.0022)) * 0.4)[:, None]
                return col, np.zeros_like(P)
            self.add("eye%d" % i, Vv, Ff, high_of(Vv, Ff), shader, self.rigid(len(Vv), "eye_" + "lr"[i]), density=2.6, uv_angle=85)

    def hands_part(self, shader, ntri=2300, up=0.06):
        """Hands and as much of the forearm above the wrist as `up` metres."""
        V = self.V
        sel = np.zeros(len(V), bool)
        for s in "lr":
            w, e = self.J["hand_" + s], self.J["lowerarm_" + s]
            ax = norm(w - e)
            arm = self.body.bw("hand_" + s, "lowerarm_" + s, "index_", "middle_", "ring_", "pinky_", "thumb_") > 0.5
            side = (V[:, 0] > 0) if s == "l" else (V[:, 0] < 0)
            sel |= arm & side & ((V - w) @ ax > -up)
        sel[self.base.NBODY:] = False
        mask = np.array([all(sel[i] for i in t) for t in self.T])
        high = B.High(*G.compact(V, list(self.T[mask]))[:2], uv=self.TUV[mask])
        Vl, Fl = G.keep_faces(V, self.body_faces(sel), [True] * len(self.body_faces(sel)))
        Vl, Fl = G.decimate(Vl, Fl, ntri)
        return self.add("hands", Vl, Fl, high, shader, self.weights(Vl, Fl, 0), density=1.35, uv_angle=75)

    # ------------------------------------------------------------ clothes
    def skirt_rings(self, z_top, z_bot, ease, flare, n=48, steps=9, sq=1.0):
        """Lofted drape around hips and legs, bottom ring first."""
        V = self.V[:self.base.NBODY]
        arm = self.body.bw("upperarm", "lowerarm", "hand", "index", "middle", "ring", "pinky", "thumb")[:self.base.NBODY]
        V = V[arm < 0.3]
        c = np.array([0, self.cy])
        th = np.linspace(0, 2 * np.pi, n, endpoint=False)
        dirs = np.stack([np.sin(th), -np.cos(th)], 1)
        rings, prev = [], None
        for z in np.linspace(z_top, z_bot, steps):
            s = V[np.abs(V[:, 2] - z) < 0.035]
            r = ((s[:, :2] - c) @ dirs.T).max(0)
            r = r + ease + flare * sstep(0, 1, (z_top - z) / (z_top - z_bot))
            if prev is not None:
                r = np.maximum(r, prev)                        # cloth hangs, it does not tuck in
            prev = r
            rings.append(np.column_stack([c + dirs * r[:, None], np.full(n, z)]))
        return rings[::-1]

    def ease(self, torso, uarm, farm, leg, neck=0.008):
        b = self.body
        parts = [(torso, b.bw("spine", "pelvis", "clavicle", "Root")), (uarm, b.bw("upperarm")),
                 (farm, b.bw("lowerarm")), (leg, b.bw("thigh", "calf", "foot", "ball")),
                 (neck, b.bw("neck", "head")), (0.003, b.bw("hand", "index", "middle", "ring", "pinky", "thumb"))]
        tot = sum(w for _, w in parts)
        return sum(e * w for e, w in parts) / np.maximum(tot, 1e-6)

    def shell(self, ease, extra=(), voxel=0.0065, smooth=18):
        """Loose cloth over the body: inflated body united with extra solids."""
        Vb = self.V[:self.base.NBODY]
        e = ease[:self.base.NBODY]
        Vi = self.V.copy()
        Vi[:self.base.NBODY] = Vb + self.N[:self.base.NBODY] * e[:, None]
        Vc, Fc, used = G.compact(Vi, self.F)
        V, F = G.join((Vc, Fc), *extra)
        V, F = G.remesh(V, F, voxel)
        V = G.smooth(V, F, smooth, 0.55)
        kd_w = G.transfer_weights(Vc, e[used][:, None].astype(np.float32), V)[:, 0]
        V = G.clearance(V, self.tree, kd_w * 0.62)
        V = G.smooth(V, F, 3, 0.5)
        return V, F

    def cut_wrists(self, V, F, back=0.0):
        for s in "lr":
            w, e = self.J["hand_" + s], self.J["lowerarm_" + s]
            ax = norm(w - e)
            co = w - ax * back
            tip = self.J["middle_03_" + s]
            V, F = G.cut(V, F, co, ax, near=lambda c, co=co, tip=tip: G.seg_dist(c, co, tip + (tip - co) * 0.8)[0] < 0.13)
        return V, F

    def cloth_weights(self, V, F, hip_z=None, hem_z=None, leg=0.85):
        W = self.weights(V, F, 4)
        hands = [i for i, n in enumerate(self.body.bones) if n.startswith(("hand", "index", "middle", "ring", "pinky", "thumb"))]
        fore = {"l": self.body.bones.index("lowerarm_l"), "r": self.body.bones.index("lowerarm_r")}
        for j in hands:
            s = self.body.bones[j][-1]
            W[:, fore[s]] += W[:, j]
            W[:, j] = 0
        if hip_z is not None:
            b = self.body.bones
            below = sstep(hip_z + 0.03, hip_z - 0.09, V[:, 2])
            armw = W[:, [i for i, n in enumerate(b) if n.startswith(("upperarm", "lowerarm"))]].sum(1)
            below = below * (armw < 0.35)
            depth = np.clip((hip_z - V[:, 2]) / (hip_z - hem_z), 0, 1)
            legw = leg * (0.25 + 0.75 * sstep(0, 0.65, depth))
            left = sstep(-0.11, 0.11, V[:, 0])
            S = np.zeros_like(W)
            S[:, b.index("pelvis")] = 1 - legw
            S[:, b.index("thigh_l")] = legw * left
            S[:, b.index("thigh_r")] = legw * (1 - left)
            W = W * (1 - below[:, None]) + S * below[:, None]
        return W / np.maximum(W.sum(1, keepdims=True), 1e-6)

    # ------------------------------------------------------------ shaders
    def cloth(self, color, tex="rough_linen", tile=0.22, contrast=0.55, bump=0.8, mott=0.16, height=None,
              paint=None, grime=1.0, seed=1, stain=0.25):
        color = np.array(color)

        def f(P, N, ao, uv):
            lum, off = B.triplanar(tex, P, N, tile)
            col = color * (1 + contrast * (lum - 1))[:, None]
            m = B.fbm(P, 11, seed)
            col *= 1 + mott * ((m - 0.5) * 3)[:, None]
            m2 = B.fbm(P, 3.5, seed + 40)
            col *= 1 + mott * 0.8 * ((m2 - 0.5) * 3)[:, None] * np.array([1.0, 0.92, 0.8])
            st = sstep(0.62, 0.78, B.fbm(P, 17, seed + 80))
            col *= 1 - (st * stain)[:, None]
            if paint:
                col = paint(P, N, col)
            if grime:
                g = sstep(0.75, 0.05, P[:, 2] + (B.fbm(P, 13, seed + 3) - 0.5) * 0.5) * grime
                col += (DIRT * (0.8 + 0.4 * B.vnoise(P, 60, seed))[:, None] - col) * (g * 0.7)[:, None]
                col += (DIRT - col) * (sstep(0.58, 0.8, B.fbm(P, 8, seed + 9)) * 0.22 * grime)[:, None]
            col *= (0.38 + 0.62 * ao)[:, None]
            off = off * bump
            if height:
                e = 0.0012
                h0 = height(P)
                grad = np.stack([(height(P + np.eye(3)[k] * e) - h0) / e for k in range(3)], 1)
                grad -= N * (grad * N).sum(1)[:, None]
                gl = np.linalg.norm(grad, axis=1)
                grad *= np.minimum(1, 1.2 / np.maximum(gl, 1e-6))[:, None]
                off = off - grad
            return col, off
        return f

    # ------------------------------------------------------------ hose and boots
    def hose(self, z_top, z_bot, shader, ntri=600, ease=0.006):
        z_bot -= 0.035
        leg = self.body.bw("thigh", "calf", "pelvis")
        sel = (leg > 0.5) & (self.V[:, 2] < z_top) & (self.V[:, 2] > z_bot)
        sel[self.base.NBODY:] = False
        Vl, Fl = G.keep_faces(self.V, self.body_faces(sel), [True] * len(self.body_faces(sel)))
        N = G.vnormals(Vl, G.tris_of(Fl))
        Vl = G.smooth(Vl + N * (ease + 0.004), Fl, 4, 0.5)
        knee = self.J["calf_l"][2]
        N = G.vnormals(Vl, G.tris_of(Fl))
        Vh, Fh = subdivide(Vl, Fl, 2)
        Nh = G.vnormals(Vh, G.tris_of(Fh))
        near = np.exp(-((Vh[:, 2] - knee) / 0.07) ** 2)
        wr = np.sin(Vh[:, 2] * 190 + G.fbm(Vh, 14) * 5) * 0.0028 * near
        ankle = np.exp(-((Vh[:, 2] - z_bot - 0.05) / 0.06) ** 2)
        wr += np.sin(Vh[:, 2] * 230 + G.fbm(Vh, 18, 4) * 4) * 0.0024 * ankle
        Vh = Vh + Nh * (wr + G.fbm(Vh, 24, 2) * 0.0015)[:, None]
        Vl, Fl = G.decimate(Vl, Fl, ntri)
        W = self.weights(Vl, Fl, 1)
        return self.add("hose", Vl, Fl, high_of(Vh, Fh), shader, W, density=0.8)

    def boots(self, z_top, shader, ntri=700, sole_col=None):
        V = self.V
        sel = V[:, 2] < z_top + 0.05
        sel[self.base.NBODY:] = False
        F = self.body_faces(sel)
        Vl, Fl = G.keep_faces(V, F, [True] * len(F))
        N = G.vnormals(Vl, G.tris_of(Fl))
        Vl = Vl + N * 0.007
        Vb, Fb = G.remesh(*self._capped(Vl, Fl), 0.0055)
        Vb = G.smooth(Vb, Fb, 14, 0.55)
        N = G.vnormals(Vb, G.tris_of(Fb))
        Vb += N * 0.004
        # ankle folds of soft leather, a welt and a flat sole
        ank = self.J["foot_l"][2]
        Vb += N * (np.sin(Vb[:, 2] * 240 + G.fbm(Vb, 16, 3) * 5) * 0.0032 * np.exp(-((Vb[:, 2] - ank - 0.035) / 0.045) ** 2))[:, None]
        welt = sstep(0.032, 0.018, Vb[:, 2])
        Nxy = N * [1, 1, 0]
        Vb += Nxy * (welt * 0.004)[:, None]
        Vb[:, 2] = np.maximum(Vb[:, 2], 0.0)
        Vb, Fb = G.cut(Vb, Fb, (0, 0, z_top), (0, 0, 1))
        Vb, Fb = G.largest_shell(Vb, Fb, 2)
        high = high_of(Vb, Fb)
        Vl, Fl = G.decimate(Vb, Fb, ntri)
        Vl = Vl.copy()
        Vl[Vl[:, 2] < 0.012, 2] = 0
        Vl, Fl, _ = G.rim(Vl, Fl, 0.008)
        W = self.weights(Vl, Fl, 2)
        # the boot is one piece of leather: the toes do not bend apart
        return self.add("boots", Vl, Fl, high, shader, W, density=0.8)

    def _capped(self, V, F):
        bm = bmesh.new()
        vs = [bm.verts.new(v) for v in V]
        for f in F:
            bm.faces.new([vs[i] for i in f])
        bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
        bm.verts.index_update()
        V2 = np.array([v.co for v in bm.verts])
        F2 = [[v.index for v in f.verts] for f in bm.faces]
        bm.free()
        return V2, F2

    def boot_shader(self, color, z_top, seed=5):
        def paint(P, N, col):
            x, y, z = P[:, 0], P[:, 1], P[:, 2]
            sole = sstep(0.024, 0.017, z)
            col = col * (1 - 0.55 * sole[:, None])
            stitch = (np.abs(z - 0.029) < 0.002) & (np.sin((x + y) * 800) > 0)
            col[stitch] *= 1.5
            col *= 1 - 0.4 * sstep(0.004, 0.0, np.abs(z - z_top + 0.025))[:, None]
            scuff = sstep(0.55, 0.75, B.fbm(P, 40, seed)) * sstep(0.12, 0.02, z)
            col += (np.array([0.36, 0.29, 0.20]) - col) * (scuff * 0.7)[:, None]
            return col
        return self.cloth(color, "brown_leather", 0.16, 0.45, 0.8, 0.15, paint=paint, grime=1.0, seed=seed)

    # ------------------------------------------------------------ hair
    def hair_shell(self, name, mask, thr, base_off, thick, ntri, shader, mat=0, lumpy=0.003, density=0.9, droop=0.0):
        V = self.V
        sel = (V[:, 2] > self.chin_z - 0.09) & (np.abs(V[:, 0]) < 0.14)
        sel[self.base.NBODY:] = False
        F = self.body_faces(sel)
        Vl, Fl = G.keep_faces(V, F, [True] * len(F))
        Vh, Fh = subdivide(Vl, Fl, 2)
        m = mask(Vh)
        keep = [np.mean(m[f]) > thr for f in Fh]
        Vh, Fh = G.keep_faces(Vh, Fh, keep)
        m = mask(Vh)
        N = G.vnormals(Vh, G.tris_of(Fh))
        N = G.norm(G.smooth(N, Fh, 6, 0.7))
        t = base_off + thick * sstep(thr, 1.0, m) + lumpy * G.fbm(Vh, 55, 3) * sstep(thr, 0.9, m)
        Vh = Vh + N * t[:, None]
        Vh[:, 2] -= droop * sstep(thr, 1.0, m)
        Vh = G.smooth(Vh, Fh, 2, 0.5)
        high = high_of(Vh, Fh)
        Vl, Fl = G.decimate(Vh, Fh, ntri)
        return self.add(name, Vl, Fl, high, shader, self.weights(Vl, Fl, 1), density=density, mat=mat, uv_angle=75)

    def hair_colour(self, P, dark, grey, frac, seed=0):
        streak = B.vnoise(P, (850, 850, 130), 20 + seed)
        fine = B.vnoise(P, (1900, 1900, 420), 21 + seed)
        col = np.array(dark) * (0.55 + 0.6 * streak + 0.35 * fine)[:, None]
        g = sstep(1 - frac - 0.22, 1 - frac + 0.22, B.fbm(P, (330, 330, 75), 22 + seed) * 0.75 + streak * 0.25)
        col += (np.array(grey) * (0.7 + 0.4 * streak + 0.2 * fine)[:, None] - col) * (g * 0.8)[:, None]
        return col

    def hair_shader(self, dark, grey=(0.6, 0.57, 0.53), frac=lambda P: 0.3, seed=0, mask=None, under=None):
        """`under` is (skin shader, the head's high surface): where the mask thins, the skin shows."""
        def f(P, N, ao, uv):
            col = self.hair_colour(P, dark, grey, frac(P), seed)
            strand = B.vnoise(P, (1000, 1000, 240), 60 + seed)
            cover = np.ones(len(P))
            if mask:
                cover = sstep(0.22, 0.88, mask(P) + (strand - 0.5) * 0.75)
            col *= (0.55 + 0.45 * ao)[:, None]
            if under:
                shade, high = under
                Q, Nq, _, suv = high.lookup(P)
                base, _ = shade(Q, Nq, np.maximum(ao, 0.75), suv)
                col = base + (col - base) * (cover * 0.94)[:, None]
            e = 0.0007
            h = lambda Q_: B.vnoise(Q_, (800, 800, 160), 30) * 0.0011
            h0 = h(P)
            grad = np.stack([(h(P + np.eye(3)[k] * e) - h0) / e for k in range(3)], 1)
            grad -= N * (grad * N).sum(1)[:, None]
            return col, -grad * (0.5 * cover)[:, None]
        return f

    def hair_alpha_shader(self, mask, dark, grey=(0.6, 0.57, 0.53), frac=lambda P: 0.3, seed=0):
        def f(P, N, ao, uv):
            col = self.hair_colour(P, dark, grey, frac(P), seed) * (0.65 + 0.35 * ao)[:, None]
            a = sstep(0.55, 0.68, B.vnoise(P, (1100, 1100, 260), 50 + seed))
            a = a * sstep(0.1, 0.7, mask(P))
            return np.column_stack([col, sstep(0.2, 0.55, a)])
        return f

    # ------------------------------------------------------------ caps
    def cap_value(self, P, theta, height):
        """Positive above the edge of a cap: the edge is given by height over the eyes against the angle
        round the head (0 at the brow, pi at the nape)."""
        th = np.abs(np.arctan2(P[:, 0], -(P[:, 1] - (self.head_j[1] - 0.005))))
        return P[:, 2] - self.eye_z - np.interp(th, theta, height)

    def cap(self, name, value, shader, ntri=520, off=0.0062, hem=0.0034, seed=1, lumpy=0.0014):
        """A close cap of cloth or leather over the skull, with a clean turned edge."""
        sel = (self.V[:, 2] > self.chin_z - 0.01) & (np.abs(self.V[:, 0]) < 0.13) & (self.body.bw("head", "neck") > 0.4)
        sel[self.base.NBODY:] = False
        F = self.body_faces(sel)
        # the ears lie flat under a cap: it is shaped over a skull without them
        V = self.V.copy()
        z = V[:, 2] - self.eye_z
        skull = np.abs(V[sel & (np.abs(z - 0.045) < 0.008), 0]).max()
        ear = sel & (z > -0.065) & (z < 0.04)
        V[ear, 0] = np.clip(V[ear, 0], -skull, skull)
        Vh, Fh = G.keep_faces(V, F, [True] * len(F))
        Vh, Fh = G.remesh(*self._capped(Vh, Fh), 0.005)          # one clean skull, nothing folded
        Vh = G.smooth(Vh, Fh, 10, 0.6)
        tree = G.bvh(Vh, Fh)
        Vh = Vh + G.vnormals(Vh, G.tris_of(Fh)) * off
        Vh = G.smooth(Vh, Fh, 6, 0.5)
        near = np.where(value(Vh) < 0.016)[0]                    # the edge sits down on the skin
        k = sstep(0.016, 0.002, value(Vh[near]))
        for i, kk in zip(near, k):
            hit, n, _, _ = tree.find_nearest(Vector(Vh[i]))
            Vh[i] = Vh[i] * (1 - kk) + (np.array(hit) + np.array(n) * 0.0034) * kk
        N = G.vnormals(Vh, G.tris_of(Fh))
        Vh = Vh + N * (G.fbm(Vh, 38, seed) * lumpy)[:, None]
        Vh, Fh = G.iso_clip(Vh, Fh, value(Vh))
        Vh, Fh = G.largest_shell(Vh, Fh)
        high = high_of(Vh, Fh)
        Vl, Fl = G.decimate(Vh, Fh, ntri)
        W = self.weights(Vl, Fl, 2)
        self.add(name, Vl, Fl, high, shader, W, density=1.25, uv_angle=70)
        edge = G.resample(G.longest_loop(Vh, Fh), 40)
        hv, hf = G.closed_tube(edge, hem, 5)
        self.add(name + "hem", hv, hf, high_of(hv, hf), shader, self.weights(np.asarray(hv), hf, 1), density=1.1)
        return high

    # ------------------------------------------------------------ belts and gear
    def band(self, name, high, z, height, shader, W_src, n=36, off=0.006, centre=None, thick=0.006, tilt=0.0,
             density=1.2):
        """A strap round a garment, found by casting outwards from the axis."""
        c = np.array([0, self.cy]) if centre is None else np.asarray(centre)
        th = np.linspace(0, 2 * np.pi, n, endpoint=False)
        rows = []
        for dz, dr in ((-height / 2, -thick), (-height / 2 * 0.8, 0.001), (height / 2 * 0.8, 0.001), (height / 2, -thick)):
            row = []
            for t in th:
                d = np.array([np.sin(t), -np.cos(t), 0])
                zz = z + dz - tilt * np.cos(t)
                r = 0.0
                for ddz in (-0.012, 0, 0.012):
                    hit = high.tree.ray_cast(Vector((c[0], c[1], z - tilt * np.cos(t) + ddz)), Vector(d), 0.6)
                    if hit[0] is not None:
                        r = max(r, hit[3])
                p = np.array([c[0], c[1], zz]) + d * (r + off + dr)
                row.append(p)
            rows.append(np.array(row))
        V, F = G.loft(rows, False)
        Ws, Vs = W_src
        W = G.transfer_weights(Vs, Ws, V)
        self.add(name, V, F, high_of(V, F), shader, W, density=density)
        return rows

    def gear(self, name, meshes, shader, bone=None, W_src=None, density=1.2, smooth_angle=True):
        V, F = G.join(*meshes)
        F = [list(f) for f in F]
        if bone:
            W = self.rigid(len(V), bone)
        else:
            W = G.transfer_weights(W_src[1], W_src[0], V)
        hv, hf = subdivide_flat(V, F)
        return self.add(name, V, F, high_of(hv, hf), shader, W, density=density)


def subdivide_flat(V, F):
    return V, [list(t) for t in G.tris_of(F)]


def box(c, ax, ay, az, power=0.45, n=10, rows=4):
    """A rounded box: centre and three half-axis vectors."""
    c, ax, ay, az = map(np.asarray, (c, ax, ay, az))
    t = np.linspace(0, 2 * np.pi, n, endpoint=False) + np.pi / n
    cx = np.sign(np.cos(t)) * np.abs(np.cos(t)) ** power
    sy = np.sign(np.sin(t)) * np.abs(np.sin(t)) ** power
    rings = []
    for h, s in ((-1, 0.72), (-0.78, 1.0), (0.78, 1.0), (1, 0.72)):
        rings.append(np.array([c + ax * x * s + ay * y * s + az * h for x, y in zip(cx, sy)]))
    V, F = G.loft(rings, True)
    if np.dot(np.cross(ax, ay), az) < 0:
        F = [f[::-1] for f in F]
    return V, F


# ---------------------------------------------------------------- pieces shared by several people
def roll(p, name, high, centre, axis, shader, W_src, n=12, length=0.05, swell=0.011, off=0.002):
    """A rolled-up sleeve or a cuff: a fat ring round a limb, found by casting outwards from it."""
    x, y, a = G.frame(axis, (0, 0, 1))
    rows = []
    for s, d in ((-length / 2, -0.004), (-length * 0.3, swell * 0.8), (-length * 0.02, swell * 0.55),
                 (length * 0.22, swell), (length / 2, -0.004)):
        row = []
        for t in np.linspace(0, 2 * np.pi, n, endpoint=False):
            d_ = x * np.cos(t) + y * np.sin(t)
            r = 0.02
            for back in (length * 0.6, length, length * 1.6):
                hit = high.tree.ray_cast(Vector(centre - a * back), Vector(d_), 0.14)
                if hit[0] is not None:
                    r = hit[3]
                    break
            wob = 0.0018 * np.sin(3 * t + s * 90)
            row.append(centre + a * (s + wob) + d_ * (r + off + d))
        rows.append(np.array(row))
    V, F = G.loft(rows, False)
    if np.dot(np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]]), V[F[0]].mean(0) - centre) < 0:
        F = [f[::-1] for f in F]
    Ws, Vs = W_src
    W = G.transfer_weights(Vs, Ws, V)
    hv, hf = subdivide(V, F, 2)
    p.add(name, V, F, high_of(hv, hf), shader, W, density=1.0)


def panel(p, name, over, rows, shader, W_src, nx=13, gap=0.012, thick=0.004, fold=0.006, pleats=9, seed=0,
          wrap=0.0, density=0.9, split=None):
    """An apron: rows of (height, half width) hung in front of a high mesh `over`.
    Below the height `split` it is cut up the middle into two flaps."""
    zs = np.array([r[0] for r in rows])
    hw = np.array([r[1] for r in rows])
    nz = 26
    Z = np.linspace(zs[0], zs[-1], nz)
    W_ = np.interp(-Z, -zs, hw)
    if split is None:
        U = np.linspace(-1, 1, nx)
    else:
        nx = nx // 2 * 2
        U = np.concatenate([np.linspace(-1, -0.006, nx // 2), np.linspace(0.006, 1, nx // 2)])
    Y = np.zeros((nz, nx))
    for i, z in enumerate(Z):
        for j, u in enumerate(U):
            x = u * W_[i]
            best = None
            for dx, dz in ((0, 0), (-0.02, 0), (0.02, 0), (0, 0.015), (0, -0.015)):
                hit = over.tree.ray_cast(Vector((x + dx, -1.0, z + dz)), Vector((0, 1, 0)), 2.0)
                if hit[0] is not None:
                    best = hit[0].y if best is None else min(best, hit[0].y)
            Y[i, j] = best if best is not None else np.nan
    for i in range(nz):                                   # beyond the body's edge: curve round
        ok = ~np.isnan(Y[i])
        if not ok.any():
            Y[i] = Y[i - 1]
            continue
        Y[i] = np.interp(U, U[ok], Y[i][ok])
        miss = ~ok
        Y[i, miss] += 0.03
    for j in range(nx):                                   # it hangs: it cannot curl back under a belly
        for i in range(1, nz):
            Y[i, j] = min(Y[i, j], Y[i - 1, j] + 0.006)
    Y = np.minimum(Y, (Y + np.pad(Y, ((0, 0), (1, 1)), "edge")[:, :-2] + np.pad(Y, ((0, 0), (1, 1)), "edge")[:, 2:]) / 3)
    V = []
    for i, z in enumerate(Z):
        down = (zs[0] - z) / (zs[0] - zs[-1])
        for j, u in enumerate(U):
            f = fold * down * np.sin(u * pleats + down * 2 + seed) + fold * 0.4 * np.sin(z * 40 + u * 4 + seed)
            part = 0 if split is None else np.sign(u) * 0.02 * sstep(split, split - 0.28, z) * (1 - abs(u)) ** 2
            V.append((u * W_[i] + part, Y[i, j] - gap - f + wrap * u * u * (1 - 0.3 * down), z + 0.006 * np.sin(u * 7 + seed) * (i == nz - 1)))
    V = np.array(V)
    F = []
    for i in range(nz - 1):
        for j in range(nx - 1):
            if split is not None and j == nx // 2 - 1 and Z[i + 1] < split:
                continue
            a = i * nx + j
            F.append([a, a + nx, a + nx + 1, a + 1])
    # front faces look toward -Y
    n_ = np.cross(V[F[0][1]] - V[F[0][0]], V[F[0][2]] - V[F[0][0]])
    if n_[1] > 0:
        F = [f[::-1] for f in F]
    Ws, Vs = W_src
    high = high_of(V, F)
    Vl, Fl = G.decimate(V, F, int(len(F) * 1.0))
    Vl, Fl, _ = G.rim(Vl, Fl, thick, 0.006)
    W = G.transfer_weights(Vs, Ws, Vl, None)
    p.add(name, Vl, Fl, high, shader, W, density=density)
    return high
