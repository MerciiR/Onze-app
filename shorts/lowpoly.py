#!/usr/bin/env python3
"""
Mini low-poly 3D-renderer op pycairo.

Platte facetten (painter's algorithm), warm zonlicht + hemel-ambient + randlicht + mist,
en 'decals': 2D-tekeningen (ogen, monden, logo's) die met een affiene matrix op een 3D-vlak
worden geplakt, zodat ze netjes meedraaien en meeschalen.
"""
import math

import cairo
import numpy as np

PI = math.pi


# ------------------------------------------------------------------ matrices
def T(x=0.0, y=0.0, z=0.0):
    M = np.eye(4)
    M[:3, 3] = (x, y, z)
    return M


def S(x, y=None, z=None):
    return np.diag([x, x if y is None else y, x if z is None else z, 1.0])


def Rx(a):
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4)
    M[1, 1], M[1, 2], M[2, 1], M[2, 2] = c, -s, s, c
    return M


def Ry(a):
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4)
    M[0, 0], M[0, 2], M[2, 0], M[2, 2] = c, s, -s, c
    return M


def Rz(a):
    c, s = math.cos(a), math.sin(a)
    M = np.eye(4)
    M[0, 0], M[0, 1], M[1, 0], M[1, 1] = c, -s, s, c
    return M


def kijk_naar(pos, doel, up=(0, 1, 0)):
    """Matrix met z-as van pos naar doel (voor schilden, speren...)."""
    pos, doel = np.asarray(pos, float), np.asarray(doel, float)
    z = doel - pos
    z /= np.linalg.norm(z) + 1e-9
    x = np.cross(up, z)
    if np.linalg.norm(x) < 1e-6:
        x = np.array([1.0, 0, 0])
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    M = np.eye(4)
    M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = x, y, z, pos
    return M


def punt(M, p=(0, 0, 0)):
    return (M @ np.array([*p, 1.0]))[:3]


def norm(v):
    v = np.asarray(v, float)
    return v / (np.linalg.norm(v) + 1e-9)


# ------------------------------------------------------------------ meshes
class Mesh:
    def __init__(self, v, f, kl):
        self.v = np.asarray(v, float)
        self.f = np.asarray(f, int).reshape(-1, 3)
        kl = np.asarray(kl, float)
        self.kl = np.tile(kl[:3], (len(self.f), 1)) if kl.ndim == 1 else kl[:, :3].copy()

    def orient(self, c=(0, 0, 0)):
        a, b, d = self.v[self.f[:, 0]], self.v[self.f[:, 1]], self.v[self.f[:, 2]]
        n = np.cross(b - a, d - a)
        m = (a + b + d) / 3
        flip = (n * (m - np.asarray(c))).sum(1) < 0
        self.f[flip] = self.f[flip][:, [0, 2, 1]]
        return self

    def filter(self, keep):
        self.f = self.f[keep]
        self.kl = self.kl[keep]
        return self

    def centra(self):
        return self.v[self.f].mean(1)

    def flip(self):
        self.f = self.f[:, [0, 2, 1]]
        return self

    def kleur(self, fn):
        """fn(centra) -> (M,3) kleuren."""
        self.kl = np.asarray(fn(self.centra()), float)
        return self


def _var(kl, n, vari, rng):
    kl = np.asarray(kl, float)[:3]
    if vari:
        return np.clip(kl[None, :] * (1 + rng.uniform(-vari, vari, (n, 1))), 0, 1)
    return np.tile(kl, (n, 1))


def bol(rx, ry=None, rz=None, nu=8, nv=6, kl=(1, 1, 1), jit=0.0, seed=0, vari=0.04):
    ry = rx if ry is None else ry
    rz = rx if rz is None else rz
    rng = np.random.default_rng(abs(int(seed)))
    v = [(0, 1, 0)]
    for j in range(1, nv):
        ph = PI * j / nv
        for i in range(nu):
            th = 2 * PI * (i + 0.5 * (j % 2)) / nu
            v.append((math.sin(ph) * math.sin(th), math.cos(ph), math.sin(ph) * math.cos(th)))
    v.append((0, -1, 0))
    v = np.array(v)
    if jit:
        v *= 1 + rng.uniform(-jit, jit, (len(v), 1))
    v *= (rx, ry, rz)
    f = []
    for i in range(nu):
        f.append((0, 1 + i, 1 + (i + 1) % nu))
    for j in range(nv - 2):
        a, b = 1 + j * nu, 1 + (j + 1) * nu
        for i in range(nu):
            i1 = (i + 1) % nu
            f.append((a + i, b + i, a + i1))
            f.append((a + i1, b + i, b + i1))
    last = len(v) - 1
    r = 1 + (nv - 2) * nu
    for i in range(nu):
        f.append((last, r + (i + 1) % nu, r + i))
    return Mesh(v, f, _var(kl, len(f), vari, rng)).orient()


def cil(r_onder, r_boven, h, n=6, kl=(1, 1, 1), y0=0.0, vari=0.04, seed=0, rot=0.0, dop=True):
    """Afgeknotte kegel langs +y van y0 tot y0+h. Radius mag (rx, rz) zijn."""
    ro = r_onder if isinstance(r_onder, tuple) else (r_onder, r_onder)
    rb = r_boven if isinstance(r_boven, tuple) else (r_boven, r_boven)
    rng = np.random.default_rng(abs(int(seed)))
    v = []
    for i in range(n):
        th = 2 * PI * i / n + rot
        v.append((ro[0] * math.sin(th), y0, ro[1] * math.cos(th)))
    for i in range(n):
        th = 2 * PI * i / n + rot
        v.append((rb[0] * math.sin(th), y0 + h, rb[1] * math.cos(th)))
    f = []
    for i in range(n):
        i1 = (i + 1) % n
        f.append((i, i1, n + i1))
        f.append((i, n + i1, n + i))
    if dop:
        v.append((0, y0, 0))
        v.append((0, y0 + h, 0))
        for i in range(n):
            i1 = (i + 1) % n
            f.append((2 * n, i, i1))
            f.append((2 * n + 1, n + i, n + i1))
    return Mesh(v, f, _var(kl, len(f), vari, rng)).orient((0, y0 + h / 2, 0))


def ledemaat(r_boven, r_onder, L, n=6, kl=(1, 1, 1), seed=0):
    """Cilinder die van 0 naar -L hangt (arm, been)."""
    return cil(r_onder, r_boven, L, n, kl, y0=-L, seed=seed)


def doos(sx, sy, sz, kl=(1, 1, 1), vari=0.04, seed=0, jit=0.0):
    rng = np.random.default_rng(abs(int(seed)))
    v = np.array([(x, y, z) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)], float)
    if jit:
        v += rng.uniform(-jit, jit, v.shape)
    v *= (sx, sy, sz)
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1),
         (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]
    return Mesh(v, f, _var(kl, 12, vari, rng)).orient()


def prisma(pts, d, kl=(1, 1, 1), vari=0.04, seed=0):
    """2D-veelhoek (x, y) uitgetrokken langs z van -d/2 tot d/2."""
    rng = np.random.default_rng(abs(int(seed)))
    pts = np.asarray(pts, float)
    x, y = pts[:, 0], pts[:, 1]
    if 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) < 0:
        pts = pts[::-1]
    n = len(pts)
    c = pts.mean(0)
    v = [(p[0], p[1], d / 2) for p in pts] + [(p[0], p[1], -d / 2) for p in pts]
    v += [(c[0], c[1], d / 2), (c[0], c[1], -d / 2)]
    f = []
    for i in range(n):
        i1 = (i + 1) % n
        f.append((i, n + i1, i1))
        f.append((i, n + i, n + i1))
        f.append((2 * n, i, i1))
        f.append((2 * n + 1, n + i1, n + i))
    return Mesh(v, f, _var(kl, len(f), vari, rng))


def vlakmesh(nx, nz, sx, sz, kl=(1, 1, 1), hoogte=None, vari=0.05, seed=0):
    """Plat raster in xz (normaal +y), optioneel hoogte(x, z)."""
    rng = np.random.default_rng(abs(int(seed)))
    xs = np.linspace(-sx / 2, sx / 2, nx + 1)
    zs = np.linspace(-sz / 2, sz / 2, nz + 1)
    v = []
    for z in zs:
        for x in xs:
            v.append((x, hoogte(x, z) if hoogte else 0.0, z))
    f = []
    for j in range(nz):
        for i in range(nx):
            a = j * (nx + 1) + i
            b = a + nx + 1
            f.append((a, b, a + 1))
            f.append((a + 1, b, b + 1))
    m = Mesh(v, f, _var(kl, len(f), vari, rng))
    # normaal omhoog
    a, b, d = m.v[m.f[:, 0]], m.v[m.f[:, 1]], m.v[m.f[:, 2]]
    n = np.cross(b - a, d - a)
    flip = n[:, 1] < 0
    m.f[flip] = m.f[flip][:, [0, 2, 1]]
    return m


def samen(*meshes):
    v, f, k, n = [], [], [], 0
    for m in meshes:
        v.append(m.v)
        f.append(m.f + n)
        k.append(m.kl)
        n += len(m.v)
    out = Mesh(np.vstack(v), np.vstack(f), np.vstack(k))
    return out


def transform(m, M):
    out = Mesh(m.v @ M[:3, :3].T + M[:3, 3], m.f.copy(), m.kl.copy())
    return out


# ------------------------------------------------------------------ licht
ZON = dict(key=(-0.55, 0.65, 0.55), keycol=(1.0, 0.86, 0.68), kk=0.72,
           sky=(0.62, 0.70, 0.85), gnd=(0.45, 0.36, 0.30), ambk=0.66,
           rimcol=(1.0, 0.78, 0.55), rimk=0.45, fogcol=(0.80, 0.82, 0.88), fogd=0.0, fog0=0.0,
           contrast=1.0, fk=0.28, fillcol=(1.0, 0.97, 0.94))


def licht(**kw):
    d = dict(ZON)
    d.update(kw)
    return d


class Cam:
    def __init__(self, pos, doel, fov=40.0, roll=0.0, W=1080, H=1920):
        self.pos = np.asarray(pos, float)
        f = norm(np.asarray(doel, float) - self.pos)
        r = norm(np.cross(f, (0, 1, 0)))
        u = np.cross(r, f)
        if roll:
            c, s = math.cos(roll), math.sin(roll)
            r, u = r * c + u * s, -r * s + u * c
        self.f, self.r, self.u = f, r, u
        self.W, self.H = W, H
        self.F = (H / 2) / math.tan(math.radians(fov) / 2)

    def proj(self, p):
        """Wereldpunten (..., 3) -> (sx, sy, z)."""
        d = np.asarray(p, float) - self.pos
        x = d @ self.r
        y = d @ self.u
        z = d @ self.f
        zz = np.maximum(z, 1e-4)
        return self.W / 2 + self.F * x / zz, self.H / 2 - self.F * y / zz, z

    def schaal(self, p):
        """Pixels per meter op punt p."""
        z = float((np.asarray(p, float) - self.pos) @ self.f)
        return self.F / max(z, 1e-3)


class Scene:
    def __init__(self):
        self.V, self.F, self.K, self.E, self.L = [], [], [], [], []
        self.B = []              # dieptebias per vlak (meter naar de camera toe)
        self.n = 0
        self.items = []          # ('decal'|'sprite', ...)

    def add(self, m, M=None, emis=0.0, laag=1, kl=None, bias=0.0):
        v = m.v if M is None else m.v @ M[:3, :3].T + M[:3, 3]
        self.V.append(v)
        self.F.append(m.f + self.n)
        self.n += len(v)
        k = m.kl if kl is None else np.tile(np.asarray(kl, float)[:3], (len(m.f), 1))
        self.K.append(k)
        self.E.append(np.full(len(m.f), float(emis)))
        self.L.append(np.full(len(m.f), laag))
        self.B.append(np.full(len(m.f), float(bias)))

    def decal(self, M, fn, r=1.0, bias=0.01, dubbel=False, laag=1):
        """fn(ctx) tekent in eenheidscoördinaten (x rechts, y omlaag, straal 1)."""
        self.items.append(('decal', M[:3, 3].copy(), M[:3, 0] * r, M[:3, 1] * r, M[:3, 2].copy(),
                           fn, bias, dubbel, laag))

    def sprite(self, p, fn, bias=0.0, laag=1):
        """fn(ctx, x, y, schaal) met schaal = pixels per meter."""
        self.items.append(('sprite', np.asarray(p, float), fn, bias, laag))

    def lijn(self, a, b, breedte, kl, laag=1, kop=None):
        """3D-lijnstuk (breedte in meter)."""
        a, b = np.asarray(a, float), np.asarray(b, float)

        def fn(ctx, cam):
            pa = cam.proj(a)
            pb = cam.proj(b)
            if pa[2] < 0.05 or pb[2] < 0.05:
                return
            w = breedte * cam.schaal((a + b) / 2)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_source_rgba(*kl)
            ctx.set_line_width(max(w, 0.8))
            ctx.move_to(pa[0], pa[1])
            ctx.line_to(pb[0], pb[1])
            ctx.stroke()
            if kop:
                kop(ctx, pa, pb, w)
        self.items.append(('lijn', (a + b) / 2, fn, 0.0, laag))

    # -------------------------------------------------------------- render
    def render(self, ctx, cam, L=ZON, lijnbreedte=1.1):
        items = []
        if self.V:
            V = np.vstack(self.V)
            F = np.vstack(self.F)
            K = np.vstack(self.K)
            E = np.concatenate(self.E)
            LA = np.concatenate(self.L)
            BI = np.concatenate(self.B) if len(self.B) == len(self.L) else np.zeros(len(LA))
            sx, sy, sz = cam.proj(V)
            A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
            n = np.cross(B - A, C - A)
            n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
            cent = (A + B + C) / 3
            naar = cam.pos - cent
            zmin = np.minimum(np.minimum(sz[F[:, 0]], sz[F[:, 1]]), sz[F[:, 2]])
            zc = (cent - cam.pos) @ cam.f
            vis = ((n * naar).sum(1) > 0) & (zmin > 0.06)
            # 2D-grootte-check (heel grote driehoeken buiten beeld mogen, maar niet degenerate)
            idx = np.nonzero(vis)[0]
            # belichting
            kd = norm(L['key'])
            nd = np.clip(n[idx] @ kd, 0, 1)[:, None]
            up = n[idx, 1:2]
            sky = np.asarray(L['sky']) * (0.5 + 0.5 * up) + np.asarray(L['gnd']) * (0.5 - 0.5 * up)
            vw = naar[idx] / (np.linalg.norm(naar[idx], axis=1, keepdims=True) + 1e-9)
            rim = (1 - np.clip((n[idx] * vw).sum(1), 0, 1))[:, None] ** 3
            base = K[idx]
            fd = norm(-cam.f + np.array((0.0, 0.35, 0.0)))
            nf = np.clip(n[idx] @ fd, 0, 1)[:, None]
            col = base * (sky * L['ambk'] + np.asarray(L['keycol']) * nd * L['kk']
                          + np.asarray(L.get('fillcol', (1, 1, 1))) * nf * L.get('fk', 0.0)) \
                + np.asarray(L['rimcol']) * rim * L['rimk'] * (0.35 + 0.65 * base)
            em = E[idx][:, None]
            col = col * (1 - em) + np.minimum(base * 1.15 + 0.08, 1) * em
            if L['fogd']:
                fz = 1 - np.exp(-np.maximum(zc[idx] - L['fog0'], 0) * L['fogd'])
                col = col * (1 - fz[:, None]) + np.asarray(L['fogcol']) * fz[:, None]
            if L.get('contrast', 1.0) != 1.0:
                col = (col - 0.5) * L['contrast'] + 0.5
            col = np.clip(col, 0, 1)
            P = np.stack([sx, sy], 1)
            tri = P[F[idx]]
            for j in range(len(idx)):
                items.append((LA[idx[j]], -(zc[idx[j]] - BI[idx[j]]), 0, j))
        else:
            tri, col = None, None
        for k, it in enumerate(self.items):
            if it[0] == 'decal':
                c, bias, laag = it[1], it[6], it[8]
            else:
                c, bias, laag = it[1], it[3], it[4]
            z = float((c - cam.pos) @ cam.f)
            if z < 0.06:
                continue
            items.append((laag, -(z - bias), 1, k))
        items.sort(key=lambda t: (t[0], t[1]))
        ctx.save()
        ctx.set_line_width(lijnbreedte)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        for laag, _, soort, j in items:
            if soort == 0:
                t = tri[j]
                ctx.set_source_rgb(*col[j])
                ctx.move_to(t[0, 0], t[0, 1])
                ctx.line_to(t[1, 0], t[1, 1])
                ctx.line_to(t[2, 0], t[2, 1])
                ctx.close_path()
                ctx.fill_preserve()
                ctx.stroke()
            else:
                it = self.items[j]
                if it[0] == 'decal':
                    _, c, ex, ey, nz, fn, bias, dubbel, _ = it
                    if not dubbel and float(nz @ (cam.pos - c)) <= 0:
                        continue
                    p0 = cam.proj(c)
                    px = cam.proj(c + ex)
                    py = cam.proj(c - ey)
                    if min(p0[2], px[2], py[2]) < 0.06:
                        continue
                    m = cairo.Matrix(px[0] - p0[0], px[1] - p0[1], py[0] - p0[0], py[1] - p0[1], p0[0], p0[1])
                    try:
                        ctx.save()
                        ctx.transform(m)
                        fn(ctx)
                        ctx.restore()
                    except cairo.Error:
                        ctx.restore()
                elif it[0] == 'sprite':
                    p = cam.proj(it[1])
                    ctx.save()
                    it[2](ctx, p[0], p[1], cam.schaal(it[1]))
                    ctx.restore()
                else:
                    ctx.save()
                    it[2](ctx, cam)
                    ctx.restore()
        ctx.restore()


def vlak_op_bol(rx, ry, rz, x, y, dz=0.003):
    """Lokaal frame op het voorvlak van een ellipsoïde (x rechts, y omhoog, z = normaal)."""
    q = 1 - (x / rx) ** 2 - (y / ry) ** 2
    z = rz * math.sqrt(max(q, 0.0))
    n = norm((x / rx ** 2, y / ry ** 2, z / rz ** 2))
    ex = norm(np.cross((0, 1, 0), n))
    ey = np.cross(n, ex)
    F = np.eye(4)
    F[:3, 0], F[:3, 1], F[:3, 2] = ex, ey, n
    F[:3, 3] = np.array((x, y, z)) + n * dz
    return F
