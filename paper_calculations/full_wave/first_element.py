"""Full-wave simulation of the first lens element in MEEP (finite differences in time, cylindrical coordinates).

Question: does the glass change the emission rate of a dipole at the focus, and how much light leaves through the opening?
The element is scaled down with its shape unchanged; --size is the inner radius in wavelengths (the real element: about
1,600). Lengths are in units of the design wavelength. pi: dipole along the optical axis (m = 0); sigma: dipole that
rotates around it (m = 1). Each run is repeated without glass on the same grid, and the result is the ratio of the two.

  python first_element.py --size 4.4 --emission pi                         emission rate, no coating
  python first_element.py --size 4.4 --emission pi --coating 1.38          with a quarter-wave layer on the air side of both surfaces
  python first_element.py --size 4.4 --emission sigma --opening            share of the light that leaves through the opening
  python first_element.py --size 1 --emission pi --shape shell             glass shell centered on the emitter; compare with shell_exact.py
  mpirun -np 4 python first_element.py --size 20 --emission pi --bandwidth 0 --resolution 25

Needs MEEP 1.29 or later (conda install -c conda-forge pymeep). Size 4.4 takes minutes, size 20 takes hours and several GB.
"""
import argparse, os, sys
import numpy as np
import meep as mp

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from lens import Lens

A = argparse.ArgumentParser()
A.add_argument('--size', type=float, default=4.4, help='inner radius in wavelengths')
A.add_argument('--emission', choices=('pi', 'sigma'), default='pi')
A.add_argument('--shape', choices=('element', 'shell'), default='element')
A.add_argument('--coating', type=float, default=0, help='index of the coating; 0: no coating')
A.add_argument('--opening', action='store_true', help='also the power through the opening')
A.add_argument('--resolution', type=float, default=20, help='grid points per wavelength')
A.add_argument('--bandwidth', type=float, default=.1, help='relative range of frequencies around the design frequency')
A.add_argument('--points', type=int, default=21, help='frequencies in this range')
A.add_argument('--time', type=float, default=400, help='periods after the source')
A.add_argument('--index', type=float, default=1.8004038)
A.add_argument('--out', default='first_element.csv')
a = A.parse_args(); mp.verbosity(0)
R, res, n, PML, GAP = a.size, a.resolution, a.index, 1.25, .5

# surfaces of the element: distance from the emitter (in inner radii) against the polar angle
L = Lens(); P = [p / L.points[0][0, 0] for p in L.points[:2]]
polar = [(np.arctan2(p[:, 1], p[:, 0]), np.hypot(*p.T)) for p in P]
if a.shape == 'shell': polar = [(np.array([0, np.pi]), np.full(2, q)) for q in (1., polar[1][1][0])]
layers = []                                                                         # coating: surfaces moved by a quarter wave along the normal, to the air side
for (t, d), side in zip(polar, (-1, 1)):
    if not a.coating: break
    h = side / (4 * a.coating * R)
    if a.shape == 'shell': layers.append((t, d + h)); continue
    p = np.c_[d * np.cos(t), d * np.sin(t)]; g = np.gradient(p, axis=0); m = np.c_[g[:, 1], -g[:, 0]]
    m /= np.hypot(*m.T)[:, None]; m *= np.sign((m * p).sum(1))[:, None]; m[0] = (1, 0); p = p + h * m
    layers.append((np.arctan2(p[:, 1], p[:, 0]), np.hypot(*p.T)))


def glass(r, z):
    """weight of the glass at a point: 1 in the glass, 0 in air, in between in the coating (linear in the permittivity)"""
    t, d = np.arctan2(r, z), np.hypot(r, z) / R; at = lambda s: np.interp(t, *s); used = t <= min(polar[0][0][-1], polar[1][0][-1])
    g = ((d > at(polar[0])) & (d < at(polar[1])) & used).astype('f4')
    if layers: g += (a.coating ** 2 - 1) / (n ** 2 - 1) * (((d <= at(polar[0])) & (d > at(layers[0]))) | ((d >= at(polar[1])) & (d < at(layers[1])))) * used
    return g


edge = [np.concatenate([d * f(t) for t, d in polar]) * R for f in (np.sin, np.cos)]
room = lambda v: np.ceil(v + GAP + PML); rmax, front, back = room(edge[0].max()), room(edge[1].max()), room(-edge[1].min() if a.shape == 'element' else R * polar[1][1][0])
if a.shape == 'shell': rmax = room(R * polar[1][1][0])
height = front + back; z0 = -(front - back) / 2                                     # the emitter is at z0 in MEEP coordinates


def simulate(with_glass):
    c, m = (mp.Ez, 0) if a.emission == 'pi' else (mp.Er, 1); cell = mp.Vector3(rmax, 0, height); geometry = []
    if with_glass:                                                                  # every grid cell gets the mean of 4 x 4 points
        k = 4; nr, nz = int(round(rmax * res)), int(round(height * res)); W = np.zeros((nr, nz), 'f4'); z = -height / 2 + (np.arange(nz * k) + .5) / (res * k) - z0
        for i in range(nr): W[i] = glass(((i * k + np.arange(k) + .5) / (res * k))[:, None], z[None, :]).mean(0).reshape(nz, k).mean(1)
        grid = mp.MaterialGrid(mp.Vector3(nr, 0, nz), mp.air, mp.Medium(index=n), weights=W[:, None, :], do_averaging=False)
        geometry = [mp.Block(center=mp.Vector3(rmax / 2), size=mp.Vector3(rmax, mp.inf, height), material=grid)]
    sim = mp.Simulation(cell_size=cell, dimensions=mp.CYLINDRICAL, m=m, resolution=res, boundary_layers=[mp.PML(PML - .25)], geometry=geometry,
                        sources=[mp.Source(mp.GaussianSource(1, fwidth=max(.2, 1.3 * a.bandwidth)), component=c, center=mp.Vector3(0, 0, z0))])
    monitors = []
    if a.opening:                                                                   # power from a small box around the emitter, and through the plane of the opening
        e = 0 if a.emission == 'pi' else 2 / res; h = .4; rim = [p[-1] * R for p in P]; F, V = mp.FluxRegion, mp.Vector3
        box = [F(center=V((e + h) / 2, 0, z0 + s * h), size=V(h - e), direction=mp.Z, weight=s) for s in (1, -1)] + [F(center=V(h, 0, z0), size=V(0, 0, 2 * h), direction=mp.R)]
        r0 = (rim[0][1] + rim[1][1]) / 2; hole = F(center=V((e + r0) / 2, 0, z0 + rim[1][0]), size=V(r0 - e), direction=mp.Z, weight=-1)
        monitors = [sim.add_flux(1, a.bandwidth, a.points, *q) for q in (box, [hole])]
    ldos = mp.dft_ldos(1, a.bandwidth, a.points); sim.run(ldos, until_after_sources=a.time if with_glass else 40)
    return np.array(sim.ldos_data), [np.array(mp.get_fluxes(q)) for q in monitors]


if a.bandwidth == 0: a.points = 1
f = np.linspace(1 - a.bandwidth / 2, 1 + a.bandwidth / 2, a.points); (r1, m1), (r0, m0) = simulate(True), simulate(False); change = r1 / r0 - 1
if mp.am_master():
    print('%s, %s, size %.1f: change of the emission rate %+.2f %% at the design wavelength, largest %.2f %%' % (a.emission, a.shape, R, 100 * change[len(f) // 2], 100 * abs(change).max()))
    rows = [f, R * f, change]; names = 'frequency,size,change_of_rate'
    if a.opening: rows += [m1[1] / m1[0], m0[1] / m0[0]]; names += ',through_opening,same_area_without_glass'; print('through the opening: %.2f %% (without glass %.2f %%)' % (100 * rows[3].mean(), 100 * rows[4].mean()))
    np.savetxt(a.out, np.transpose(rows), delimiter=',', header=names, comments='', fmt='%.6f')
