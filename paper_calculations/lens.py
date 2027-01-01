"""The collector of the paper in OHARA S-LAH65VS: geometry, glass data and ray tracing in the plane of the axis.

Lengths are in mm. The emitter is at the origin, x is the optical axis (the beam leaves towards +x), y is the distance
from the axis. Emission angles are measured from +x. The surfaces are in lens_S-LAH65VS.csv, written by make_lens.m
with the design code of this repository.
"""
import csv, os
import numpy as np
from scipy.interpolate import CubicSpline

HERE = os.path.dirname(os.path.abspath(__file__))
WAVELENGTH = 0.6328                                  # design wavelength, um
# dispersion formula and internal transmittance of 10 mm, OHARA glass catalog (file OHARA_260701.AGF, 2026-07-01)
SELLMEIER = ((1.76068422, 0.00853607198), (0.414128906, 0.0301826383), (1.33415439, 98.09421))
TAU10_UM = [.35, .36, .37, .38, .39, .40, .42, .44, .46, .48, .50, .55, .60, .65, .70, .80, .90, 1.0, 1.2, 1.4, 1.6, 1.8, 2.0]
TAU10 = [.83, .89, .934, .957, .971, .979, .987, .991, .993, .996, .997, .999, .999, .999, .999, .999, .999, .999, .999, .998, .996, .989, .968]


def index(um=WAVELENGTH):
    """refractive index of S-LAH65VS"""
    L = np.asarray(um, float) ** 2
    return np.sqrt(1 + sum(a * L / (L - b) for a, b in SELLMEIER))


def tau10(um=WAVELENGTH):
    """internal transmittance of 10 mm of glass"""
    return np.interp(um, TAU10_UM, TAU10)


def integrate(y, x):
    return np.sum((y[1:] + y[:-1]) * np.diff(x), axis=0) / 2


def power(emission):
    """emitted power per unit emission angle a (rad), normalized to 1 over the full sphere"""
    return {'pi': lambda a: .75 * np.sin(a) ** 3,
            'sigma': lambda a: 3 / 8 * np.sin(a) * (1 + np.cos(a) ** 2)}[emission]


class Lens:
    def __init__(self, path=os.path.join(HERE, 'lens_S-LAH65VS.csv')):
        rows = [r for r in csv.reader(open(path)) if r and not r[0].startswith(('#', 'surface'))]
        d = np.array(rows, float)
        self.points = [d[d[:, 0] == j + 1, 1:3] for j in range(8)]                    # 8 surfaces, design ray by design ray
        self.alpha = np.arctan2(self.points[0][:, 1], self.points[0][:, 0])           # emission angle of every design ray
        self.alpha_max = self.alpha[-1]                                               # edge of the rear opening
        t = np.arange(len(self.alpha), dtype=float)
        self.t, self.sx, self.sy = t, [], []
        for p in self.points:
            self.sx.append(CubicSpline(t, p[:, 0])); self.sy.append(CubicSpline(t, p[:, 1]))
        self.radius = self.points[7][:, 1].max()                                      # radius of the collimated beam
        self.arc = []
        for j in range(8):                                                            # arc length along every surface
            u = np.linspace(0, t[-1], 40001)
            s = np.hypot(self.sx[j](u, 1), self.sy[j](u, 1))
            self.arc.append((u, np.r_[0, np.cumsum((s[1:] + s[:-1]) / 2 * np.diff(u))]))

    def trace(self, a, n=None, height=None):
        """Trace rays with emission angles a (rad) through all eight surfaces.

        height: None, or a function (j, s) -> (h, dh/ds): height error of surface j at the arc length s (mm), along the
        normal in the direction of travel. The error tilts the normal; the phase follows to first order from h.
        Returns a dict: exit point x, y; exit angle; ok; incidence and refraction angles (8 x rays); path in glass (mm);
        opd, the change of the optical path caused by the height errors (mm).
        """
        n = index() if n is None else n
        x, y, dx, dy = np.zeros_like(a), np.zeros_like(a), np.cos(a), np.sin(a)
        u = np.interp(a, self.alpha, self.t); ok = np.ones(a.shape, bool)
        opd, glass, T1, T2 = np.zeros_like(a), np.zeros_like(a), [], []
        for j in range(8):
            X, Y = self.sx[j], self.sy[j]
            for _ in range(30):                                                       # Newton iteration for the intersection
                g = (X(u) - x) * dy - (Y(u) - y) * dx
                u = np.clip(u - np.clip(g / (X(u, 1) * dy - Y(u, 1) * dx), -3, 3), 0, self.t[-1])
            px, py, tx, ty = X(u), Y(u), X(u, 1), Y(u, 1)
            ok &= np.abs((px - x) * dy - (py - y) * dx) < 1e-6
            q = np.hypot(tx, ty); tx, ty = tx / q, ty / q
            nx, ny = -ty, tx
            s = np.sign(nx * dx + ny * dy); nx, ny = nx * s, ny * s                   # normal in the direction of travel
            n1, n2 = (1., n) if j % 2 == 0 else (n, 1.)
            if j % 2: glass += np.hypot(px - x, py - y)
            h = 0.
            if height is not None:
                h, slope = height(j, np.interp(u, *self.arc[j]))
                nx, ny = nx - slope * s * tx * s, ny - slope * s * ty * s
                q = np.hypot(nx, ny); nx, ny = nx / q, ny / q
            c1 = nx * dx + ny * dy; k = n1 / n2; c2 = np.sqrt(1 - k * k * (1 - c1 * c1))
            opd += h * (n1 * c1 - n2 * c2)
            T1.append(np.arccos(np.clip(c1, -1, 1))); T2.append(np.arccos(np.clip(c2, -1, 1)))
            dx, dy = k * dx + (c2 - k * c1) * nx, k * dy + (c2 - k * c1) * ny
            x, y = px, py
        return dict(x=x, y=y, angle=np.arctan2(dy, dx), ok=ok, theta1=np.array(T1), theta2=np.array(T2), glass=glass, opd=opd)
