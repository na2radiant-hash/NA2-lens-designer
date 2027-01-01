"""Three-dimensional ray trace of an emitter that is not at the focus: several emitters in one collector (fig. S7).

The collector is designed for 780 nm. The emitter is moved by 0 to 500 um across or along the optical axis. Rays cover the whole emission sphere, weighted with the
pattern of a dipole along the optical axis (pi) or of a dipole that rotates around it (sigma). A ray is collected when it
crosses all eight surfaces in order and leaves forwards. Ideal antireflection coating. Writes outputs/several_emitters.csv.
"""
import csv, os
import numpy as np
from lens import Lens, index, HERE


def trace3d(L, n, o, d):
    """rays from the point o (mm, x along the axis) with directions d (3 x N); returns ok, exit directions"""
    N = d.shape[1]; p = np.repeat(np.asarray(o, float)[:, None], N, 1); ok = np.ones(N, bool)
    u = np.interp(np.arctan2(np.hypot(d[1], d[2]), d[0]), L.alpha, L.t); T = L.t[-1]
    for j in range(8):
        X, Y = L.sx[j], L.sy[j]
        s = np.maximum(np.hypot(X(u) - p[0], Y(u) - np.hypot(p[1], p[2])), 1e-6)
        for _ in range(40):                                                         # Newton iteration for the distance s and the surface parameter u
            x, y = X(u), Y(u); tx, ty = X(u, 1), Y(u, 1)
            q = p + s * d; r = np.hypot(q[1], q[2]); F, G = q[0] - x, r - y; rs = (q[1] * d[1] + q[2] * d[2]) / np.maximum(r, 1e-12)
            D = -d[0] * ty + rs * tx; D = np.where(np.abs(D) < 1e-9, 1e-9, D)       # Jacobian of (F, G) in (s, u)
            ds, du = (F * ty - G * tx) / D, (rs * F - d[0] * G) / D
            s = s + np.clip(ds, -2, 2); u = np.clip(u + np.clip(du, -3, 3), 0, T)
        q = p + s * d; r = np.hypot(q[1], q[2]); ok &= (np.hypot(q[0] - X(u), r - Y(u)) < 1e-6) & (s > 0)
        tx, ty = X(u, 1), Y(u, 1); w = np.hypot(tx, ty); rr = np.maximum(r, 1e-12); m = np.array([-ty, tx * q[1] / rr, tx * q[2] / rr]) / w
        c = np.einsum('ij,ij->j', m, d); m = m * np.sign(c); c = np.abs(c)
        e = (1 / n) if j % 2 == 0 else n; k = 1 - e ** 2 * (1 - c ** 2); ok &= k > 0
        d = e * d + (np.sqrt(np.maximum(k, 0)) - e * c) * m; d = d / np.sqrt((d ** 2).sum(0)); p = q
    return ok & (d[0] > 0), d


def main():
    os.makedirs(os.path.join(HERE, 'outputs'), exist_ok=True); L = Lens(os.path.join(HERE, 'lens_S-LAH65VS_780nm.csv')); rows = []
    nt, nf = 4000, 48; th = (np.arange(nt) + .5) * np.pi / nt; ph = (np.arange(nf // 2) + .5) * 2 * np.pi / nf           # half of the sphere; the other half is its mirror image
    TH, PH = (a.ravel() for a in np.meshgrid(th, ph)); D = np.array([np.cos(TH), np.sin(TH) * np.cos(PH), np.sin(TH) * np.sin(PH)])
    weight = {'pi': np.sin(TH) ** 3, 'sigma': np.sin(TH) * (1 + np.cos(TH) ** 2)}
    for um in (.74, .78, .82):
        for way, e in (('across', (0, 1, 0)), ('along +', (1, 0, 0)), ('along -', (-1, 0, 0))):
            for dist in (0, 100, 200, 300, 390, 400, 500):
                if dist == 0 and way != 'across': continue
                ok, d = trace3d(L, index(um), np.array(e) * dist * 1e-3, D); row = [round(um * 1000), way, dist]
                for k, w in weight.items():
                    w = w / w.sum(); c = w[ok].sum(); v = (d[:, ok] * w[ok]).sum(1) / c; row += ['%.4f' % c]
                    if k == 'pi': row += ['%.3f' % np.degrees(np.arctan2(v[1], v[0]))]
                rows.append(row); print('%d nm, %-7s %3d um: pi %s (mean direction %s deg), sigma %s' % (*row[:3], row[3], row[4], row[5]), flush=True)
    with open(os.path.join(HERE, 'outputs', 'several_emitters.csv'), 'w', newline='') as f:
        csv.writer(f).writerows([('wavelength_nm', 'direction', 'distance_um', 'collected_pi', 'mean_direction_deg', 'collected_sigma')] + rows)


if __name__ == '__main__':
    main()
