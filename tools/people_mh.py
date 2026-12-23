"""MakeHuman base mesh, morph targets, fitted assets and the game_engine rig, read straight from
their data files with numpy (the MPFB2 add-on itself is not needed).  All CC0.
Coordinates returned are Blender's: metres, +Z up, the person faces -Y, their left is +X."""
import os, gzip, json, subprocess, zipfile, urllib.request
import numpy as np

DATA = os.environ.get("PEOPLE_DATA", "/home/claude/work/rpg/people/dl")
MPFB = os.path.join(DATA, "mpfb2/src/mpfb/data")
SYS = os.path.join(DATA, "sys")
PH = os.path.join(DATA, "ph")
PH_ASSETS = ["rough_linen", "poly_wool_herringbone", "brown_leather", "hessian_230", "caban",
             "fabric_leather_01", "wool_boucle", "worn_planks", "rusty_metal_02", "oak_veneer_01",
             "thatch_roof_angled"]
SYS_URL = "https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip"


def fetch():
    """Get the source assets into DATA if they are not there yet."""
    os.makedirs(PH, exist_ok=True)
    if not os.path.isdir(MPFB):
        subprocess.check_call(["git", "clone", "-q", "--depth", "1",
                               "https://github.com/makehumancommunity/mpfb2", os.path.join(DATA, "mpfb2")])
    get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "asset-fetch"}), timeout=300).read()
    if not os.path.isdir(os.path.join(SYS, "skins")):
        z = os.path.join(DATA, "sys.zip")
        if not os.path.exists(z):
            open(z, "wb").write(get(SYS_URL))
        zipfile.ZipFile(z).extractall(SYS)
    for a in PH_ASSETS:
        if not os.path.exists(os.path.join(PH, a + "_diff.jpg")):
            f = json.loads(get("https://api.polyhaven.com/files/" + a))
            open(os.path.join(PH, a + "_diff.jpg"), "wb").write(get(f["Diffuse"]["1k"]["jpg"]["url"]))
            open(os.path.join(PH, a + "_nor.jpg"), "wb").write(get(f["nor_gl"]["1k"]["jpg"]["url"]))


def to_bl(v):
    """MakeHuman (decimetres, +Y up, facing +Z) to Blender metres."""
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], -1) * 0.1


def read_obj(path):
    V, VT, F, FT, G = [], [], [], [], []
    g = ""
    for l in open(path):
        p = l.split()
        if not p:
            continue
        if p[0] == "v":
            V.append([float(x) for x in p[1:4]])
        elif p[0] == "vt":
            VT.append([float(x) for x in p[1:3]])
        elif p[0] == "g":
            g = p[1] if len(p) > 1 else ""
        elif p[0] == "f":
            idx = [c.split("/") for c in p[1:]]
            F.append([int(c[0]) - 1 for c in idx])
            FT.append([int(c[1]) - 1 if len(c) > 1 and c[1] else 0 for c in idx])
            G.append(g)
    return np.array(V), np.array(VT) if VT else np.zeros((1, 2)), F, FT, G


class Base:
    def __init__(self):
        self.V, self.VT, self.F, self.FT, self.G = read_obj(os.path.join(MPFB, "3dobjs/base.obj"))
        self.NBODY = 13380

    def target(self, name, w, V):
        if abs(w) < 1e-4:
            return
        p = os.path.join(MPFB, "targets", name + ".target.gz")
        a = np.array([l.split()[:4] for l in gzip.open(p, "rt") if l.strip() and l[0] != "#"], float)
        if a.ndim != 2:                  # the all-average target is empty
            return
        V[a[:, 0].astype(int)] += a[:, 1:] * w

    def morph(self, gender, age, muscle=0.5, weight=0.5, details=()):
        """gender 0 female .. 1 male; age in years; muscle/weight 0..1 (0.5 average)."""
        V = self.V.copy()
        a = np.clip((age - 25) / 65.0, 0, 1)
        ages = {"young": 1 - a, "old": a}
        gen = {"female": 1 - gender, "male": gender}
        def part(x, lo, hi):
            d = (x - 0.5) * 2
            return {"average" + lo: 1 - abs(d), ("max" if d > 0 else "min") + lo: abs(d)}
        mus, wei = part(muscle, "muscle", 0), part(weight, "weight", 0)
        for g, wg in gen.items():
            for ag, wa in ages.items():
                if wg * wa < 1e-4:
                    continue
                self.target("macrodetails/caucasian-%s-%s" % (g, ag), wg * wa, V)
                for m, wm in mus.items():
                    for k, wk in wei.items():
                        self.target("macrodetails/universal-%s-%s-%s-%s" % (g, ag, m, k), wg * wa * wm * wk, V)
        for name, w in details:
            if "*" in name:                                    # both sides
                for s in "lr":
                    self.target(name.replace("*", s), w, V)
            else:
                self.target(name, w, V)
        return V

    def joint(self, V, name):
        return V[self.jidx(name)].mean(0)

    def jidx(self, name):
        if not hasattr(self, "_j"):
            self._j = {}
            for f, g in zip(self.F, self.G):
                if g.startswith("joint"):
                    self._j.setdefault(g, set()).update(f)
            self._j = {k: sorted(v) for k, v in self._j.items()}
        return self._j[name]


def fit_clothes(folder, name, V):
    """Fit a .mhclo asset to the morphed base (MakeHuman coordinates). Returns verts, uvs, faces, faceuvs."""
    d = os.path.join(SYS, folder, name)
    fn = [f for f in os.listdir(d) if f.endswith(".mhclo")][0]
    lines = open(os.path.join(d, fn)).read().split("\n")
    scale = [1.0, 1.0, 1.0]
    obj, out, reading = None, [], False
    for l in lines:
        p = l.split()
        if not p:
            continue
        if p[0] in ("x_scale", "y_scale", "z_scale"):
            i = "xyz".index(p[0][0])
            scale[i] = abs(V[int(p[1])][i] - V[int(p[2])][i]) / float(p[3])
        elif p[0] == "obj_file":
            obj = p[1]
        elif p[0] == "verts":
            reading = True
        elif reading:
            if len(p) == 1 and p[0].isdigit():
                out.append(V[int(p[0])])
            elif len(p) >= 9:
                i = [int(x) for x in p[:3]]
                w = np.array([float(x) for x in p[3:6]])
                off = np.array([float(x) for x in p[6:9]]) * scale
                out.append(w @ V[i] + off)
            else:
                reading = False
    _, VT, F, FT, _ = read_obj(os.path.join(d, obj))
    return np.array(out), VT, F, FT


class Body:
    """One morphed person: body surface, joints, skin weights, scaled so that it stands on z=0."""
    def __init__(self, base, height, **kw):
        self.base = base
        mh = base.morph(**kw)
        bl = to_bl(mh)
        body = bl[:base.NBODY]
        self.floor = body[:, 2].min()
        self.k = height / (body[:, 2].max() - self.floor)
        self.mh = mh
        self.V = self.xf(bl)
        rig = json.load(open(os.path.join(MPFB, "rigs/standard/rig.game_engine.json")))
        rig = rig.get("bones", rig)
        def point(d):
            if d["strategy"] == "CUBE":
                return base.joint(self.V, d["cube_name"])
            if d["strategy"] == "MEAN":
                return self.V[d["vertex_indices"]].mean(0)
            return self.V[d["vertex_index"]]
        order, names = [], list(rig)
        while names:                                           # parents first
            for n in list(names):
                if not rig[n]["parent"] or rig[n]["parent"] in order:
                    order.append(n)
                    names.remove(n)
        self.bones = order
        self.parent = {n: rig[n]["parent"] or None for n in order}
        self.head = {n: point(rig[n]["head"]) for n in order}
        self.tail = {n: point(rig[n]["tail"]) for n in order}
        self.head["Root"] = np.zeros(3)
        self.tail["Root"] = np.array([0, 0.1, 0])
        w = json.load(open(os.path.join(MPFB, "rigs/standard/weights.game_engine.json")))["weights"]
        W = np.zeros((len(self.V), len(order)), np.float32)
        for j, n in enumerate(order):
            for i, x in w.get(n, []):
                W[i, j] = x
        W[:, 0][W.sum(1) < 1e-6] = 1
        self.W = W / W.sum(1, keepdims=True)

    def xf(self, bl):
        out = bl.copy()
        out[..., 2] -= self.floor
        return out * self.k

    def asset(self, folder, name):
        v, vt, f, ft = fit_clothes(folder, name, self.mh)
        return self.xf(to_bl(v)), vt, f, ft

    def bw(self, *prefixes):
        """Total skin weight of each vertex on the bones whose names start with one of the prefixes."""
        j = [i for i, n in enumerate(self.bones) if n.startswith(prefixes)]
        return self.W[:, j].sum(1)
