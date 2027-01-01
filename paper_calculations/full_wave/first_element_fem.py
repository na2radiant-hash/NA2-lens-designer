"""The same question as first_element.py, solved with finite elements (NGSolve) instead of finite differences.

Solves only for the field that the glass adds: curl curl E - k^2 eps E = k^2 (eps - 1) E_dipole, where E_dipole is the
exact field of the dipole in free space. The source is smooth and lives only in the glass, so no mesh is needed around the
point dipole. Change of the emission rate = -(6 pi eps0 / k^3) Im[p* . E(0)] / |p|^2, for the time factor exp(+i w t).
Axisymmetric, fields ~ exp(-i m phi): m = 0 for pi (dipole along the axis), m = 1 for sigma (dipole that rotates around it).
Unknowns: E_r, E_z (edge elements) and psi = r E_phi / i (nodal elements). Lengths in wavelengths; stretched-coordinate PML.

  python first_element_fem.py --size 1 --emission pi --shape shell         compare with shell_exact.py
  python first_element_fem.py --size 4.4 --emission sigma --points 21 --bandwidth .1

Needs NGSolve (pip install ngsolve).
"""
import argparse, os, sys, time
import numpy as np
import ngsolve as ng
from netgen.geom2d import SplineGeometry

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from lens import Lens

A = argparse.ArgumentParser()
A.add_argument('--size', type=float, default=2., help='inner radius in wavelengths')
A.add_argument('--emission', choices=('pi', 'sigma'), default='pi')
A.add_argument('--shape', choices=('element', 'shell'), default='element')
A.add_argument('--order', type=int, default=5)
A.add_argument('--mesh', type=float, default=.5, help='largest triangle, in wavelengths inside the medium')
A.add_argument('--bandwidth', type=float, default=0)
A.add_argument('--points', type=int, default=1)
A.add_argument('--index', type=float, default=1.8004038)
A.add_argument('--out', default='first_element_fem.csv')
a = A.parse_args(); R, n, PML, GAP = a.size, a.index, 1., .5

P = [p / Lens().points[0][0, 0] * R for p in Lens().points[:2]]                     # the two surfaces, (z, r)
if a.shape == 'shell':
    t = np.linspace(0, np.pi, 400); P = [np.c_[q * np.cos(t), q * np.sin(t)] for q in (R, R * P[1][0, 0] / R)]
step = .1 / a.index                                                                 # curves as polylines with short segments


def thin(p):
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]; u = np.linspace(0, s[-1], max(int(s[-1] / step), 40)); q = np.c_[np.interp(u, s, p[:, 0]), np.interp(u, s, p[:, 1])]
    q[0, 1] = 0; q[-1, 1] *= q[-1, 1] > 1e-9; return q


inner, outer = thin(P[0]), thin(P[1]); zmin, zmax, rmax = min(inner[:, 0].min(), outer[:, 0].min()) - GAP, outer[:, 0].max() + GAP, outer[:, 1].max() + GAP
geo = SplineGeometry(); add = lambda z, r: geo.AppendPoint(r, z)                    # x = r, y = z
box = [add(zmin - PML, 0), add(zmin - PML, rmax + PML), add(zmax + PML, rmax + PML), add(zmax + PML, 0)]; o = add(0, 0)
ii, oo = [add(*p) for p in inner], [add(*p) for p in outer]
line = lambda p, q, left, right, bc='': geo.Append(['line', p, q], leftdomain=left, rightdomain=right, **({'bc': bc} if bc else {}))
# domain 1: air, domain 2: glass; the surfaces run from the front of the axis to the back, with the emitter on their right side
for c, l, r in ((ii, 2, 1), (oo, 1, 2)):
    for p, q in zip(c, c[1:]): line(p, q, l, r)
closed = a.shape == 'shell'
if closed: line(box[3], oo[0], 1, 0, 'axis'); line(oo[0], ii[0], 2, 0, 'axis'); line(ii[0], o, 1, 0, 'axis'); line(o, ii[-1], 1, 0, 'axis'); line(ii[-1], oo[-1], 2, 0, 'axis'); line(oo[-1], box[0], 1, 0, 'axis')
else: line(ii[-1], oo[-1], 2, 1); line(box[3], oo[0], 1, 0, 'axis'); line(oo[0], ii[0], 2, 0, 'axis'); line(ii[0], o, 1, 0, 'axis'); line(o, box[0], 1, 0, 'axis')
line(box[0], box[1], 1, 0, 'wall'); line(box[1], box[2], 1, 0, 'wall'); line(box[2], box[3], 1, 0, 'wall')
geo.SetMaterial(1, 'air'); geo.SetMaterial(2, 'glass'); geo.SetDomainMaxH(1, a.mesh); geo.SetDomainMaxH(2, a.mesh / n)
mesh = ng.Mesh(geo.GenerateMesh(maxh=a.mesh))

r, z = ng.x, ng.y; eps = mesh.MaterialCF({'glass': n ** 2, 'air': 1.}); C = 6.
ramp = lambda u: ng.IfPos(u, u, 0) / PML; ur, uz = ramp(r - rmax), ramp(z - zmax) + ramp(zmin - z)
sr, sz = 1 - 1j * C * ur ** 2, 1 - 1j * C * uz ** 2; rt = r - 1j * C * PML * ur ** 3 / 3
m = 0 if a.emission == 'pi' else 1
V = ng.HCurl(mesh, order=a.order, complex=True, dirichlet='wall|axis' if m else 'wall')
if m: V = V * ng.H1(mesh, order=a.order + 1, complex=True, dirichlet='wall|axis')


def rate(f):
    """change of the emission rate at the relative frequency f (size of the element: R f wavelengths)"""
    k = 2 * np.pi * f; d = ng.sqrt(r * r + z * z); s, c = r / d, z / d; g = ng.exp(-1j * k * d); far, near = k ** 2 / d, 1 / d ** 3 + 1j * k / d ** 2
    if m == 0: src = (g * s * c * (3 * near - far), g * (far * (1 - c * c) + (3 * c * c - 1) * near))
    else: w = g / np.sqrt(2); src = (w * (far * (1 - s * s) + (3 * s * s - 1) * near), w * s * c * (3 * near - far)); srcphi = -1j * w * (far - near)
    if m: (E, psi), (v, chi) = V.TnT()
    else: E, v = V.TnT()
    K = ng.BilinearForm(V, symmetric=True, condense=True); L = ng.LinearForm(V); dx = ng.dx(bonus_intorder=4)
    K += rt / (sr * sz) * ng.curl(E) * ng.curl(v) * dx - k ** 2 * eps * (rt * sz / sr * E[0] * v[0] + rt * sr / sz * E[1] * v[1]) * dx
    L += k ** 2 * (n ** 2 - 1) * r * (src[0] * v[0] + src[1] * v[1]) * ng.dx(definedon=mesh.Materials('glass'), bonus_intorder=8)
    if m:
        p, q = ng.grad(psi), ng.grad(chi)
        K += (sz / (rt * sr) * (p[0] + m * E[0]) * (q[0] + m * v[0]) + sr / (rt * sz) * (p[1] + m * E[1]) * (q[1] + m * v[1]) - k ** 2 * eps * sr * sz / rt * psi * chi) * dx
        L += k ** 2 * (n ** 2 - 1) * srcphi * (-1j) * chi * ng.dx(definedon=mesh.Materials('glass'), bonus_intorder=8)
    u = ng.GridFunction(V)
    with ng.TaskManager():                                                          # the unknowns inside the triangles are eliminated first
        K.Assemble(); L.Assemble(); L.vec.data += K.harmonic_extension_trans * L.vec
        u.vec.data = K.mat.Inverse(V.FreeDofs(True), inverse='sparsecholesky') * L.vec; u.vec.data += K.harmonic_extension * u.vec; u.vec.data += K.inner_solve * L.vec
    e0 = (u if not m else u.components[0])(mesh(1e-3, 0.)); p = e0[1] if m == 0 else np.sqrt(2) * e0[0]
    return -1.5 / k ** 3 * np.imag(p)


t0 = time.time(); f = np.linspace(1 - a.bandwidth / 2, 1 + a.bandwidth / 2, a.points) if a.points > 1 else np.array([1.]); change = np.array([rate(x) for x in f])
np.savetxt(a.out, np.c_[f, R * f, change], delimiter=',', header='frequency,size,change_of_rate', comments='', fmt='%.6f')
print('%s, %s, size %.1f: change of the emission rate %+.3f %% at the design wavelength, largest %.3f %% (%d unknowns, %.0f s)' % (a.emission, a.shape, R, 100 * change[len(f) // 2], 100 * abs(change).max(), V.ndof, time.time() - t0), flush=True)
