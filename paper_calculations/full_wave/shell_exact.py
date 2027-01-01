"""Emission rate of a dipole at the center of a spherical glass shell, exact solution (l = 1 spherical waves).

Worst case for the collector: all reflections return to the emitter in phase. Also the check of first_element.py --shape shell.
  python shell_exact.py 1 4.4 20        inner radii in wavelengths; outer radius = 6.4 x inner radius, the front of the first element
"""
import sys
import numpy as np
from scipy.special import spherical_jn, spherical_yn

N, RATIO = 1.8004038, 6.4


def rate(x, n=N, outer=None, coating=None):
    """emission rate / rate in free space: from the field at the emitter, and from the power that leaves"""
    k = 2 * np.pi; z = lambda s, q: spherical_jn(1, q) + s * 1j * spherical_yn(1, q); dz = lambda s, q: (spherical_jn(1, q, True) + s * 1j * spherical_yn(1, q, True)) * q + z(s, q)
    edges, index = [x, outer or RATIO * x], [1., n, 1.]; w = np.array([1, 0], complex)          # outgoing and incoming wave, from the outside inwards
    if coating: q = 1 / (4 * coating); edges, index = [x - q, x, edges[1], edges[1] + q], [1., coating, n, coating, 1.]
    for m in range(len(edges) - 1, -1, -1):
        i, o = k * index[m] * edges[m], k * index[m + 1] * edges[m]
        E = (w[0] * dz(1, o) + w[1] * dz(-1, o)) / o; H = index[m + 1] * (w[0] * z(1, o) + w[1] * z(-1, o))
        w = np.linalg.solve(np.array([[dz(1, i) / i, dz(-1, i) / i], [index[m] * z(1, i), index[m] * z(-1, i)]]), [E, H])
    s = w[0] - w[1]; return 1 + 2 * (w[1] / s).real, 1 / abs(s) ** 2


if __name__ == '__main__':
    print('limits for reflections in phase: %.3f to %.3f' % (1 / N ** 2, N ** 2))
    for x in [float(v) for v in sys.argv[1:]] or [1., 4.4, 20.]:
        r = np.array([rate(x * u) for u in np.linspace(1 - .25 / x, 1 + .25 / x, 4001)]); c = np.array([rate(x * u, coating=1.38) for u in np.linspace(1 - .25 / x, 1 + .25 / x, 401)])
        print('inner radius %5.1f wavelengths: rate %.3f at this size, %.3f to %.3f when the size changes by half a wavelength (two solutions agree to %.0e); with a quarter-wave layer of MgF2 %.3f to %.3f'
              % (x, rate(x)[0], r[:, 0].min(), r[:, 0].max(), abs(r[:, 0] - r[:, 1]).max(), c[:, 0].min(), c[:, 0].max()))
