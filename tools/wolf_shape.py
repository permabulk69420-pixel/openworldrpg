"""The body of the wolf, in metres: x to his left and right, y up, z forward. A soup of soft shapes that run into each other, made
into a skin. Also his bones, for the shapes hang on them. Used by tools/wolf.py."""

import fast_simplification
import numpy as np
from scipy.interpolate import PchipInterpolator
from skimage.measure import marching_cubes

UP, FORE = np.array([0.0, 1, 0]), np.array([0.0, 0, 1])

# name: (hangs on, where it turns)
BONES = {
    "Hips": (None, (0, 0.690, -0.360)),
    "Loin": ("Hips", (0, 0.715, -0.215)),
    "Ribs": ("Loin", (0, 0.715, -0.070)),
    "Chest": ("Ribs", (0, 0.705, 0.090)),
    "NeckA": ("Chest", (0, 0.700, 0.250)),
    "NeckB": ("NeckA", (0, 0.765, 0.350)),
    "Head": ("NeckB", (0, 0.850, 0.445)),
    "Jaw": ("Head", (0, 0.838, 0.505)),
    "TailA": ("Hips", (0, 0.700, -0.470)),
    "TailB": ("TailA", (0, 0.610, -0.545)),
    "TailC": ("TailB", (0, 0.490, -0.590)),
    "TailD": ("TailC", (0, 0.375, -0.620)),
}
SIDES = ((1, "L"), (-1, "R"))
FORELEG = {"Blade": (0.052, 0.770, 0.165), "Arm": (0.082, 0.590, 0.290), "Elbow": (0.084, 0.435, 0.178), "Wrist": (0.080, 0.178, 0.222), "Paw": (0.080, 0.058, 0.243)}
HINDLEG = {"Thigh": (0.066, 0.655, -0.385), "Shin": (0.086, 0.462, -0.275), "Hock": (0.080, 0.238, -0.462), "Foot": (0.080, 0.055, -0.428)}
for s, side in SIDES:
    for leg, first in ((FORELEG, "Chest"), (HINDLEG, "Hips")):
        on = first
        for n, (x, y, z) in leg.items():
            BONES[n + side] = (on, (x * s, y, z))
            on = n + side
    BONES["Ear" + side] = ("Head", (0.050 * s, 0.955, 0.478))
    BONES["Lid" + side] = ("Head", (0.0450 * s, 0.9035, 0.5880))
BONES = {k: (p, np.array(v, float)) for k, (p, v) in BONES.items()}

# Along the body: where, underside, top, half as wide.
TRUNK = [(-0.500, 0.610, 0.640, 0.010), (-0.480, 0.545, 0.708, 0.060), (-0.425, 0.485, 0.748, 0.092), (-0.340, 0.468, 0.770, 0.102), (-0.240, 0.488, 0.780, 0.094),
         (-0.130, 0.476, 0.784, 0.104), (-0.010, 0.440, 0.788, 0.120), (0.100, 0.408, 0.797, 0.129), (0.190, 0.396, 0.808, 0.128), (0.270, 0.408, 0.804, 0.118),
         (0.335, 0.445, 0.785, 0.099), (0.385, 0.510, 0.745, 0.070), (0.410, 0.580, 0.680, 0.030)]
# Along the head, without the lower jaw.
SKULL = [(0.405, 0.840, 0.925, 0.030), (0.430, 0.815, 0.950, 0.064), (0.470, 0.803, 0.972, 0.086), (0.510, 0.802, 0.977, 0.091), (0.545, 0.808, 0.970, 0.087),
         (0.575, 0.816, 0.956, 0.076), (0.600, 0.822, 0.940, 0.065), (0.628, 0.826, 0.923, 0.055), (0.665, 0.829, 0.908, 0.0475), (0.705, 0.830, 0.899, 0.0430),
         (0.738, 0.832, 0.893, 0.0380), (0.758, 0.837, 0.888, 0.0300), (0.768, 0.847, 0.880, 0.0150)]
JAW = [(0.480, 0.802, 0.850, 0.026), (0.520, 0.797, 0.848, 0.040), (0.580, 0.797, 0.846, 0.047), (0.640, 0.801, 0.844, 0.043), (0.700, 0.805, 0.844, 0.036),
       (0.732, 0.809, 0.843, 0.0300), (0.748, 0.817, 0.841, 0.0190)]


# The tail: where it runs, and how thick it is with its fur.
_t = PchipInterpolator([0, 1, 2, 3, 4], [BONES[k][1] for k in ("TailA", "TailB", "TailC", "TailD")] + [(0, 0.278, -0.640)])
_r = PchipInterpolator([0, 0.8, 1.6, 2.5, 3.2, 3.8, 4], [0.034, 0.043, 0.054, 0.056, 0.042, 0.016, 0.004])
TAIL = [(_t(u), float(_r(u))) for u in np.linspace(0, 4, 17)]


class Soup:
    def __init__(self, low, high, step):
        self.step, self.low = step, np.array(low, float)
        self.x, self.y, self.z = (a.astype("f") for a in np.ogrid[tuple(slice(a, b, step) for a, b in zip(low, high))])
        self.X = np.abs(self.x)
        self.f = None

    def join(self, v, k):
        """The two run into each other over about k metres."""
        self.f = v if self.f is None else np.minimum(self.f, v) - (0.25 / k) * np.maximum(0, k - np.abs(self.f - v)) ** 2

    def blob(self, at, r, k=0.02, tilt=0.0):
        """tilt leans its top forward."""
        (cx, cy, cz), (a, b, c) = at, r
        C, S = np.cos(tilt), np.sin(tilt)
        u, v = (self.y - cy) * C + (self.z - cz) * S, (self.z - cz) * C - (self.y - cy) * S
        q = np.sqrt(((self.X - cx) / a) ** 2 + (u / b) ** 2 + (v / c) ** 2)
        g = np.sqrt(((self.X - cx) / a**2) ** 2 + (u / b**2) ** 2 + (v / c**2) ** 2)
        self.join((q * (q - 1) / np.maximum(g, 1e-5)).astype("f"), k)

    def limb(self, p, q, r0, r1, k=0.02, wide=1.0, bulge=0.0):
        """From p to q, so thick at each end; `wide` is how wide it is for how deep, and `bulge` how much thicker in the middle."""
        p, q = np.array(p, float), np.array(q, float)
        d = q - p
        w = [(self.X - p[0]), self.y - p[1], self.z - p[2]]
        t = np.clip((w[0] * d[0] + w[1] * d[1] + w[2] * d[2]) / (d @ d), 0, 1)
        r = r0 + (r1 - r0) * t + bulge * 4 * t * (1 - t)
        side = (w[0] - d[0] * t) / wide
        self.join((np.sqrt(side**2 + (w[1] - d[1] * t) ** 2 + (w[2] - d[2] * t) ** 2) - r).astype("f"), k)

    def tube(self, points, k, wide=1.0):
        """A string of round pieces, (at, how thick) each, that keeps its thickness where they meet."""
        whole, at = self.f, None
        for (p, r0), (q, r1) in zip(points, points[1:]):
            self.f = None
            self.limb(p, q, r0, r1, wide=wide)
            at = self.f if at is None else np.minimum(at, self.f)
        self.f = whole
        self.join(at, k)

    def loft(self, rows, k, square=2.0):
        rows = np.array(rows)
        lo, hi = rows[0, 0], rows[-1, 0]
        low, high, w = np.moveaxis(PchipInterpolator(rows[:, 0], rows[:, 1:])(self.z.clip(lo, hi)).astype("f"), -1, 0)
        end = np.maximum(lo - self.z, self.z - hi)
        u, v = self.X / w, np.abs(2 * self.y - low - high) / (high - low)
        n = (u**square + v**square) ** (1 / square)
        self.join(np.maximum(end, (n - 1) * np.minimum(w, (high - low) / 2)).astype("f"), k)

    def skin(self, count):
        v, t, _, _ = marching_cubes(self.f, 0, spacing=(self.step,) * 3, allow_degenerate=False)
        v = v + self.low
        v, t = fast_simplification.simplify(v.astype("f"), t, target_count=count, agg=4)
        a, b, c = v[t].transpose(1, 0, 2)
        if np.sum(a * np.cross(b, c)) < 0:
            t = t[:, ::-1].copy()
        return v.astype(float), t


def paw(s, at, long, wide):
    x, y, z = at
    s.blob((x, 0.036, z + 0.012), (wide * 0.95, 0.030, long * 0.55), 0.018)
    for toe in (-1.5, -0.5, 0.5, 1.5):
        ahead = long * (0.62 if abs(toe) < 1 else 0.42)
        s.limb((x + toe * wide * 0.40, 0.038, z + ahead * 0.45), (x + toe * wide * 0.52, 0.0185, z + ahead), 0.0185, 0.0165, 0.009)


def body(step=0.0045, count=15000):
    s = Soup((-0.19, -0.004, -0.70), (0.19, 1.02, 0.80), step)
    s.loft(TRUNK, 0.01, 2.2)
    # Shoulder blade and what lies over it, upper arm, and the breast between the legs.
    s.blob((0.070, 0.660, 0.205), (0.066, 0.160, 0.100), 0.040, 0.30)
    s.blob((0.074, 0.540, 0.235), (0.060, 0.115, 0.080), 0.036, -0.25)
    s.blob((0.0, 0.560, 0.330), (0.078, 0.130, 0.085), 0.050, -0.20)
    # Haunch: broad above, and drawn in to the knee.
    s.blob((0.062, 0.625, -0.385), (0.064, 0.130, 0.115), 0.040, -0.15)
    s.limb((0.066, 0.610, -0.385), (0.084, 0.470, -0.300), 0.092, 0.058, 0.035, 0.72, 0.006)
    s.limb((0.070, 0.560, -0.440), (0.082, 0.400, -0.385), 0.060, 0.034, 0.035, 0.75)
    # The fold of skin before the thigh, and the belly drawn up.
    s.blob((0.066, 0.505, -0.245), (0.034, 0.060, 0.070), 0.045, 0.45)
    # Neck: thick with fur, and lower than one thinks.
    s.limb((0, 0.690, 0.270), (0, 0.850, 0.408), 0.140, 0.094, 0.060, 0.88)
    s.limb((0, 0.620, 0.330), (0, 0.782, 0.440), 0.098, 0.062, 0.060, 1.0)
    s.limb((0, 0.770, 0.170), (0, 0.900, 0.420), 0.050, 0.062, 0.070, 1.1)
    # Head: skull, cheeks with their ruff, brows, and the pads that the whiskers grow on.
    s.loft(SKULL, 0.030, 2.3)
    s.blob((0.056, 0.872, 0.512), (0.045, 0.060, 0.055), 0.030, 0.35)
    s.blob((0.074, 0.848, 0.455), (0.048, 0.085, 0.050), 0.035, 0.55)
    s.blob((0.050, 0.800, 0.478), (0.046, 0.058, 0.055), 0.040, 0.50)
    # The corner of the mouth, and the throat that the jaw goes into.
    s.blob((0.041, 0.818, 0.540), (0.024, 0.028, 0.050), 0.024, 0.10)
    s.blob((0, 0.796, 0.525), (0.044, 0.026, 0.055), 0.030, 0.15)
    s.blob((0.043, 0.9290, 0.577), (0.026, 0.014, 0.030), 0.022, -0.45)
    s.blob((0.045, 0.883, 0.592), (0.022, 0.018, 0.030), 0.022, -0.20)
    s.blob((0.0230, 0.848, 0.722), (0.0210, 0.0230, 0.036), 0.014)
    s.blob((0, 0.893, 0.690), (0.021, 0.011, 0.060), 0.012, 0.08)
    # Where the eyes lie.
    hollow = 1 - np.sqrt(((s.X - 0.0625) / 0.0160) ** 2 + ((s.y - 0.9050) / 0.0110) ** 2 + ((s.z - 0.6010) / 0.0170) ** 2)
    s.f = np.maximum(s.f, (0.009 * hollow).astype("f"))
    # Forelegs.
    f = {k: np.array(v) for k, v in FORELEG.items()}
    s.limb(f["Arm"], f["Elbow"] + (0, 0.010, -0.004), 0.062, 0.046, 0.030, 0.80)
    s.limb(f["Elbow"] + (0, 0.010, 0.012), f["Wrist"] + (0, 0.02, 0), 0.050, 0.0240, 0.030, 0.84, -0.001)
    s.blob(tuple(f["Elbow"] + (0.004, 0.006, -0.022)), (0.022, 0.028, 0.022), 0.018)
    s.blob(tuple(f["Wrist"]), (0.0245, 0.030, 0.0275), 0.014)
    s.limb(f["Wrist"], f["Paw"], 0.0230, 0.0235, 0.012, 0.95)
    paw(s, f["Paw"], 0.086, 0.040)
    # Hind legs, with the heel standing out behind.
    h = {k: np.array(v) for k, v in HINDLEG.items()}
    s.limb(h["Shin"] + (0, 0.0, 0.004), h["Hock"] + (0, 0.030, 0.012), 0.057, 0.0235, 0.026, 0.72, 0.003)
    s.limb(h["Hock"] + (0, 0.030, -0.018), h["Hock"] + (0, 0.115, 0.045), 0.0135, 0.020, 0.018)
    s.limb(h["Hock"] + (0, 0.022, -0.016), h["Hock"] + (0, -0.01, 0.0), 0.0165, 0.0235, 0.014)
    s.limb(h["Hock"], h["Foot"], 0.0235, 0.0220, 0.012, 0.92)
    paw(s, h["Foot"], 0.082, 0.037)
    # Tail.
    s.tube(TAIL, 0.030)
    return s.skin(count)


def jaw(step=0.003, count=1500):
    s = Soup((-0.06, 0.77, 0.46), (0.06, 0.86, 0.77), step)
    s.loft(JAW, 0.01, 2.4)
    s.blob((0, 0.812, 0.722), (0.022, 0.0125, 0.022), 0.012)
    return s.skin(count)


def look(meshes, path, views, size=560):
    """A quick grey picture from a few sides, to judge the shape by."""
    import cv2
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene

    v = np.concatenate([m[0] for m in meshes]).astype("f")
    t = np.concatenate([m[1] + sum(len(n[0]) for n in meshes[:i]) for i, m in enumerate(meshes)]).astype(np.int32)
    scene = EmbreeScene()
    keep = TriangleMesh(scene, v, t)  # noqa: F841
    a, b, c = v[t].transpose(1, 0, 2)
    fn = np.cross(b - a, c - a)
    vn = np.zeros_like(v)
    for i in range(3):
        np.add.at(vn, t[:, i], fn)
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
    out = []
    for yaw, pitch, at, wide in views:
        y, p = np.radians(yaw), np.radians(pitch)
        back = np.array([np.sin(y) * np.cos(p), np.sin(p), np.cos(y) * np.cos(p)])
        right = np.cross(UP, back)
        right /= np.linalg.norm(right)
        up = np.cross(back, right)
        g = (np.arange(size) + 0.5) / size - 0.5
        o = np.array(at) + back * 3 + (g[None, :, None] * right - g[:, None, None] * up) * wide
        d = np.broadcast_to(-back, o.shape).reshape(-1, 3).astype("f")
        r = scene.run(o.reshape(-1, 3).astype("f"), d.copy(), output=True)
        hit = r["primID"] >= 0
        q = t[r["primID"][hit]]
        n = vn[q[:, 0]] * (1 - r["u"][hit] - r["v"][hit])[:, None] + vn[q[:, 1]] * r["u"][hit][:, None] + vn[q[:, 2]] * r["v"][hit][:, None]
        sun = np.array([0.45, 0.75, 0.48])
        img = np.full((size * size, 3), 235.0)
        img[hit] = ((0.30 + 0.25 * np.clip(n[:, 1], -1, 1) + 0.55 * np.clip(n @ sun, 0, 1)) * 215)[:, None]
        out.append(img.reshape(size, size, 3).clip(0, 255).astype(np.uint8))
    rows = [np.hstack(out[i : i + 3]) for i in range(0, len(out), 3)]
    cv2.imwrite(path, np.vstack(rows))


VIEWS = [(90, 3, (0, 0.52, 0.0), 1.55), (40, 12, (0, 0.52, 0.0), 1.55), (0, 4, (0, 0.52, 0), 1.25), (180, 8, (0, 0.5, 0), 1.25), (70, 5, (0, 0.88, 0.55), 0.52), (12, 4, (0, 0.88, 0.55), 0.42)]

if __name__ == "__main__":
    import sys
    import time

    t0 = time.time()
    b, j = body(), jaw()
    print("%.0f s, %d and %d triangles" % (time.time() - t0, len(b[1]), len(j[1])))
    look([b, j], sys.argv[1] if len(sys.argv) > 1 else "/tmp/wolf_shape.png", VIEWS)
