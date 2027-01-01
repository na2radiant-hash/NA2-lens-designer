"""Coupling of the collected light into a single-mode fiber, and its tolerance to surface errors (Eq. 9; Fig. 5).

1. Coupling of an ideal collector, relative to all emitted light: overlap of the beam with the Gaussian mode of the fiber,
   without a polarization converter and with an ideal one. The width of the mode is chosen to give the largest overlap.
2. Figure errors: every surface gets an independent smooth random height error h with the same peak-to-valley (PV) value
   and a correlation function exp(-r^2 / 2 lc^2). "map": h varies in both directions of the surface, and PV is its range
   over the whole used surface. "rings": h varies only along the meridian, as in scripts/lib/paper_sim/sim_tolerance.m, so
   the error is symmetric around the axis. The change of the optical path, sum of h (n1 cos t1 - n2 cos t2), gives the
   phase error of every ray. Coupling relative to the ideal collector, after polarization correction and beam shaping:
   |<exp(i phase)>|^2, averaged over the collected power. Overlap of the beams of two collectors without fibers:
   |<exp(i (phase 1 - phase 2))>|^2.
3. Polishing ripple: concentric rings on all eight surfaces. Coupling as in 2, and light that misses the beam radius 1 m away.
4. Dispersion: the glass path differs from ray to ray, so a change of the wavelength changes the shape of the wavefront.
   Coupling relative to the design wavelength, for fixed optics and for optics that are refocused.
Writes outputs/fiber_coupling.csv. The full run takes about five minutes; "--quick" uses a tenth of the random collectors.
"""
import csv, os
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import minimize_scalar
from lens import Lens, index, integrate, power, HERE, WAVELENGTH

LAM = WAVELENGTH * 1e-3                                                             # mm
OUT = os.path.join(HERE, 'outputs')


def ideal(L):
    rho = CubicSpline(L.alpha[1:], L.points[7][1:, 1]); a = np.linspace(L.alpha[1], L.alpha_max, 200001); r, dr = rho(a), rho(a, 1)
    def coupling(p):                                                                # p: power per unit angle that has the polarization of the fiber
        g = np.sqrt(np.maximum(p(a), 0) * 2 * np.pi * r * dr)
        s = minimize_scalar(lambda w: -integrate(g * np.exp(-(r / w) ** 2), a) ** 2 / (np.pi * w ** 2 / 2), bounds=(10, 120), method='bounded'); return -s.fun, s.x
    same = lambda a: 3 / 16 * np.sin(a) * (1 + np.cos(a)) ** 2                       # part of sigma+ light that keeps the sense of rotation
    return [('pi, no converter', 0., 0.), ('pi, ideal converter', *coupling(power('pi'))), ('sigma+, no converter', *coupling(same)), ('sigma+, ideal converter', *coupling(power('sigma')))]


PV = 1 / np.array([5, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36, 38, 40, 45, 50, 55, 60, 70.])   # wavelengths


def sensitivity(L, a):
    """change of the optical path per unit height error of every surface (8 x rays)"""
    R = L.trace(a); n = [(1., index()) if j % 2 == 0 else (index(), 1.) for j in range(8)]
    return np.array([n[j][0] * np.cos(R['theta1'][j]) - n[j][1] * np.cos(R['theta2'][j]) for j in range(8)])


def rings(L, a, lc, rng):
    """path change per unit PV of one random collector, errors symmetric around the axis"""
    path = 0
    for j in range(8):
        u, arc = L.arc[j]; ds = lc / 10; g = np.arange(-3 * lc, arc[-1] + 3 * lc + ds, ds); k = np.arange(-30, 31) * ds
        h = np.convolve(rng.standard_normal(len(g)), np.exp(-(k / lc) ** 2), 'same'); i = (g >= 0) & (g <= arc[-1])
        path = path + np.interp(np.interp(np.interp(a, L.alpha, L.t), u, arc), g, h / np.ptp(h[i])) * L.dn[j]
    return path[:, None]


def maps(L, a, lc, rng, azimuths=96, modes=256):
    """path change per unit PV of one random collector, height maps that vary in both directions (rays x azimuths)"""
    ring = lambda x, y, m: np.c_[np.full(m, x), y * np.cos(np.arange(m) * 2 * np.pi / m), y * np.sin(np.arange(m) * 2 * np.pi / m)]
    if getattr(L, 'grid', (None,))[0] != (lc, len(a)):
        whole, hit, d, t = [], [], lc / 2.5, np.interp(a, L.alpha, L.t)
        for j in range(8):
            u, arc = L.arc[j]; v = np.interp(np.linspace(0, arc[-1], max(int(arc[-1] / d) + 1, 8)), arc, u)
            whole.append(np.concatenate([ring(x, y, max(int(2 * np.pi * y / d) + 1, 1)) for x, y in zip(L.sx[j](v), L.sy[j](v))]).astype('f4'))
            hit.append(np.concatenate([ring(x, y, azimuths) for x, y in zip(L.sx[j](t), L.sy[j](t))]).astype('f4'))
        L.grid = ((lc, len(a)), whole, hit)
    path = 0
    for j in range(8):                                                              # sum of plane waves with a Gaussian spectrum
        K = (rng.standard_normal((3, modes)) / lc).astype('f4'); p = rng.uniform(0, 2 * np.pi, modes).astype('f4')
        f = lambda P: np.concatenate([np.cos(P[i:i + 100000] @ K + p).sum(1) for i in range(0, len(P), 100000)])
        g, h = f(L.grid[1][j]), f(L.grid[2][j]); path = path + (h / (max(g.max(), h.max()) - min(g.min(), h.min()))).reshape(len(a), azimuths) * L.dn[j][:, None]
    return path


def figure_errors(L, kind, lc, lenses, seed=1):
    """mean coupling relative to the ideal collector, and mean overlap of two collectors, for every value in PV"""
    a = np.linspace(1e-3, L.alpha_max * .9999, 240 if kind is maps else 8001); L.dn = sensitivity(L, a); w = power('pi')(a); w = w / w.sum()
    rng = np.random.default_rng(seed); overlap = lambda path: [abs(w @ np.exp(2j * np.pi * path * p).mean(1)) ** 2 for p in PV]; one, two = [], []; last = None
    for i in range(lenses):
        path = kind(L, a, lc, rng); one.append(overlap(path))
        if i % 2: two.append(overlap(path - last))
        last = path
    return np.mean(one, 0), np.mean(two, 0)


def dispersion(L, nm):
    """coupling relative to the design wavelength for light shifted by nm: fixed optics, refocused optics"""
    a = np.linspace(1e-4, L.alpha_max * .9999, 8001); w = power('pi')(a); w /= integrate(w, a); R = L.trace(a); um = WAVELENGTH + nm * 1e-3
    phase = (index(um) - index()) * R['glass'] / (um * 1e-3); q = (R['y'] / L.radius) ** 2; keep = lambda c: abs(integrate(w * np.exp(2j * np.pi * (phase + c * q)), a)) ** 2
    c = -np.polyfit(q, phase, 1, w=np.sqrt(w))[0]; return keep(0), max(keep(v) for v in c * np.linspace(.7, 1.3, 601))


def main(quick=1):
    os.makedirs(OUT, exist_ok=True); L = Lens(); rows = []
    for name, eta, w in ideal(L): print('%-26s %.2f %% of all emitted light (mode radius %.1f mm)' % (name, 100 * eta, w)); rows.append((name, '%.4f' % eta))
    at = lambda m, p: 100 * np.interp(p, PV[::-1], m[::-1]); need = lambda m: np.exp(np.interp(.99, m, np.log(PV)))
    for kind, lc, n in ((maps, .5, 24), (maps, 1, 100), (maps, 2, 400), (maps, 5, 800), (rings, .5, 400), (rings, 1, 400), (rings, 2, 400), (rings, 5, 400)):
        m, v = figure_errors(L, kind, lc, max(n // quick, 2))
        print('%-5s correlation length %.1f mm: lambda/10 keeps %.1f %%, lambda/20 %.1f %%; 99 %% needs lambda/%.1f = %.1f nm | two collectors: %.1f %%, %.1f %%; 99 %% at lambda/%.1f'
              % (kind.__name__, lc, at(m, .1), at(m, .05), 1 / need(m), need(m) * LAM * 1e6, at(v, .1), at(v, .05), 1 / need(v)), flush=True)
        rows += [('%s, correlation length %g mm, lambda/%g, %s' % (kind.__name__, lc, round(1 / p, 3), c), '%.4f' % x) for c, q in (('coupling', m), ('two collectors', v)) for p, x in zip(PV, q)]
    a = np.linspace(1e-4, L.alpha_max * .99999, 60001); r0 = L.trace(a); rng = np.random.default_rng(1)
    for amp, period in ((30, .1), (30, .3), (30, 1.), (6, .1), (6, 1.)):
        loss, keep = {'pi': [], 'sigma': []}, []
        for _ in range(20):
            ph = rng.uniform(0, 2 * np.pi, 8); q = 2 * np.pi / period; A = amp * 1e-6
            r = L.trace(a, height=lambda j, u: (A * np.cos(q * u + ph[j]), -A * q * np.sin(q * u + ph[j])))
            y = np.where(r['ok'] & r0['ok'], r['y'], r0['y']) + np.where(r['ok'] & r0['ok'], r['angle'] - r0['angle'], 0) * 1000
            for e in loss: p = power(e)(a); loss[e].append(integrate(p * (y > L.radius), a) / integrate(p, a))
            p = power('pi')(a); keep.append(abs(integrate(p * np.exp(2j * np.pi * r['opd'] / LAM), a) / integrate(p, a)) ** 2)
        print('ripple %2d nm, spacing %.1f mm: lost at 1 m: pi %.3f %%, sigma %.3f %%; keeps %.1f %% of the fiber coupling' % (amp, period, 100 * np.mean(loss['pi']), 100 * np.mean(loss['sigma']), 100 * np.mean(keep)))
        rows += [('ripple %d nm, %.1f mm: lost at 1 m, pi' % (amp, period), '%.6f' % np.mean(loss['pi'])), ('same, sigma', '%.6f' % np.mean(loss['sigma'])), ('same, fiber coupling kept', '%.4f' % np.mean(keep))]
    for nm in (.005, .008, .01, .02, .05, .1, .2, .5, 1., 2.):
        d = dispersion(L, nm); print('light %.3f nm from the design wavelength keeps %.1f %% of the fiber coupling, refocused %.1f %%' % (nm, 100 * d[0], 100 * d[1]))
        rows += [('shifted by %g nm, %s' % (nm, k), '%.4f' % v) for k, v in zip(('fixed optics', 'refocused'), d)]
    with open(os.path.join(OUT, 'fiber_coupling.csv'), 'w', newline='') as f: csv.writer(f).writerows([('quantity', 'value')] + rows)


if __name__ == '__main__':
    import sys
    main(10 if '--quick' in sys.argv else 1)
