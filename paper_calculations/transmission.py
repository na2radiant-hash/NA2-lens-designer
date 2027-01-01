"""Light lost by reflection, by absorption and through the rear opening (Materials and Methods, Eqs. 5 to 8; figs. S5, S6).

Every ray is followed through the eight surfaces with the Fresnel equations for TE and TM polarization, without a coating
and with one quarter-wave layer of MgF2 (index 1.38) on every surface. Reflected light is counted as lost.
pi emission is TM polarized; sigma emission has a TE part (weight 1) and a TM part (weight cos^2 of the emission angle).
Writes outputs/transmission_vs_angle.csv, outputs/efficiency.csv and outputs/fig_S6_transmission.png / .pdf.
"""
import csv, os
import numpy as np
from lens import Lens, index, tau10, integrate, HERE, WAVELENGTH

N_COATING = 1.38
OUT = os.path.join(HERE, 'outputs')


def surface(n1, n2, t1, coated, um, design=WAVELENGTH):
    """complex transmission amplitudes (TE, TM) of one surface, normalized so that |t|^2 is the transmitted power"""
    c1 = np.cos(t1); s = n1 * np.sin(t1); c2 = np.sqrt(1 - (s / n2) ** 2); cc = np.sqrt(1 - (s / N_COATING) ** 2)
    def pair(a, b, ca, cb, tm):
        p, q = (b * ca, a * cb) if tm else (a * ca, b * cb)
        return (p - q) / (p + q), 2 * a * ca / (p + q)
    out = []
    for tm in (False, True):
        if coated:
            (r1, q1), (r2, q2) = pair(n1, N_COATING, c1, cc, tm), pair(N_COATING, n2, cc, c2, tm)
            ph = np.exp(2j * np.pi * N_COATING * cc * (design / 4 / N_COATING) / um)
            t = q1 * q2 * ph / (1 + r1 * r2 * ph ** 2)
        else:
            t = pair(n1, n2, c1, c2, tm)[1] + 0j
        out.append(t * np.sqrt(n2 * c2 / (n1 * c1)))
    return out


def lens_transmission(rays, coated, um=WAVELENGTH, n=None):
    """product over the eight surfaces"""
    n = index(um) if n is None else n
    te, tm = 1 + 0j, 1 + 0j
    for j, t1 in enumerate(rays['theta1']):
        a, b = surface(*((1., n) if j % 2 == 0 else (n, 1.)), t1, coated, um); te, tm = te * a, tm * b
    return te, tm


def efficiency(a, rays, te, tm, absorb):
    w = np.sin(a) * rays['ok'] * absorb
    return {'pi': integrate(.75 * np.sin(a) ** 2 * abs(tm) ** 2 * w, a),
            'sigma': integrate(3 / 8 * (abs(te) ** 2 + np.cos(a) ** 2 * abs(tm) ** 2) * w, a)}


def opening(theta):
    """collected fraction without reflection, opening of half-angle theta (rad): pi (Eq. 2), sigma (Eq. 5)"""
    c = np.cos(theta)
    return {'pi': (2 + 3 * c - c ** 3) / 4, 'sigma': (4 + 3 * c + c ** 3) / 8}


def main():
    os.makedirs(OUT, exist_ok=True); L = Lens(); rows = []
    a = np.linspace(1e-5, L.alpha_max, 20001); R = L.trace(a); R['ok'][:] = True             # the rays at the rim of the opening are counted
    half = np.pi - L.alpha_max; col = opening(half)
    print('opening %.2f deg, collected: pi %.2f %%, sigma %.2f %%' % (np.degrees(2 * half), 100 * col['pi'], 100 * col['sigma']))
    grid = np.linspace(0, .6, 600001); print('sigma reaches 99 %% at a full opening of %.1f deg' % np.degrees(2 * grid[np.argmin(abs(opening(grid)['sigma'] - .99))]))
    for b in (30, 90):
        q = np.cos(np.radians(b)) ** 2; print('linear dipole tilted by %d deg: %.2f %%' % (b, 100 * (q * col['pi'] + (1 - q) * col['sigma'])))
    one = np.ones_like(a); T10 = float(tau10()); absorb = T10 ** (R['glass'] / 10); curves = {}
    for name, coated, ab in (('no coating', False, absorb), ('no coating, no absorption', False, one), ('MgF2', True, absorb), ('MgF2, no absorption', True, one)):
        te, tm = lens_transmission(R, coated); e = efficiency(a, R, te, tm, ab); curves[coated] = (abs(te) ** 2, abs(tm) ** 2); rows.append((name, e['pi'], e['sigma']))
        print('%-26s overall efficiency: pi %.2f %%, sigma %.2f %%' % (name, 100 * e['pi'], 100 * e['sigma']))
        if name == 'MgF2, no absorption':
            print('   per surface: pi %.2f %%, sigma %.2f %%; reflected: pi %.2f %%, sigma %.2f %%' % tuple(100 * v for v in ((e['pi'] / col['pi']) ** .125, (e['sigma'] / col['sigma']) ** .125, 1 - e['pi'] / col['pi'], 1 - e['sigma'] / col['sigma'])))
            w = 3 / 8 * np.sin(a); c2 = np.cos(a) ** 2; pe, pm = np.unwrap(np.angle(te)), np.unwrap(np.angle(tm))
            ts, tp = te * np.exp(-.5j * (pe + pm)), tm * np.exp(-.5j * (pe + pm))             # without the phase that the two polarizations share
            ov = abs(integrate(w * (c2 * tp + ts), a)) ** 2 / integrate(w * (c2 * abs(tp) ** 2 + abs(ts) ** 2), a) / integrate(w * (c2 + 1), a)
            print('   sigma: overlap of the polarization pattern with an ideal lens %.2f %%' % (100 * ov))
            air = sum(np.cos(R['theta1' if j % 2 == 0 else 'theta2'][j]) for j in range(8)) * 2 * np.pi / (4 * N_COATING)
            print('   phase that the layers add, common to both polarizations: %.2f waves over the beam; without a correction it keeps %.1f %% of the fiber coupling for pi'
                  % (np.ptp((pe + pm) / 2 - air) / 2 / np.pi, 100 * abs(integrate(np.sin(a) ** 3 * np.exp(1j * ((pe + pm) / 2 - air)), a) / integrate(np.sin(a) ** 3, a)) ** 2))
    i1 = np.degrees(R['theta1']); w = np.tile(.75 * np.sin(a) ** 3, 8); o = np.argsort(np.maximum(i1, np.degrees(R['theta2'])).ravel()); ang = np.maximum(i1, np.degrees(R['theta2'])).ravel()[o]
    for nm, p in (('pi', .75 * np.sin(a) ** 3), ('sigma', 3 / 8 * np.sin(a) * (1 + np.cos(a) ** 2))):
        q = np.cumsum(np.tile(p, 8)[o]); print('largest angle of incidence %.1f deg; %s: 95 %% of the light below %.1f deg (angle in air)' % (i1.max(), nm, ang[np.searchsorted(q, .95 * q[-1])]))
    # other wavelengths: same lens and same layer, with the dispersion and the absorption of the glass
    print('wavelength, n, pi and sigma efficiency (%), absorbed share of pi (%), rms deflection of the rays (mrad)')
    um = np.array([.40, .42, .44, .46, .493, .52, .55, .56, .57, .58, .60, .6328, .66, .67, .68, .70]); b = np.linspace(1e-4, L.alpha_max * .9999, 4001); r0 = L.trace(b); wb = .75 * np.sin(b) ** 3
    for l in um:
        r = L.trace(b, index(l)); ab = tau10(l) ** (r['glass'] / 10); r['ok'][:] = True; e = efficiency(b, r, *lens_transmission(r, True, l), ab); e0 = efficiency(b, r, *lens_transmission(r, True, l), np.ones_like(b))
        d = r['angle'] - r0['angle']; print('  %.0f nm  %.4f  %.2f  %.2f  %.2f  %.1f' % (1000 * l, index(l), 100 * e['pi'], 100 * e['sigma'], 100 * (1 - e['pi'] / e0['pi']), 1e3 * np.sqrt(np.average(d ** 2, weights=wb))))
    with open(os.path.join(OUT, 'efficiency.csv'), 'w', newline='') as f:
        c = csv.writer(f); c.writerow(('surfaces', 'pi', 'sigma')); c.writerows((r[0], '%.4f' % r[1], '%.4f' % r[2]) for r in rows)
    with open(os.path.join(OUT, 'transmission_vs_angle.csv'), 'w', newline='') as f:
        c = csv.writer(f); c.writerow(('emission_angle_deg', 'TE_coated', 'TM_coated', 'TE_uncoated', 'TM_uncoated'))
        for k in range(0, len(a), 100): c.writerow(['%.4f' % np.degrees(a[k])] + ['%.5f' % v[k] for v in (*curves[True], *curves[False])])
    figure(np.degrees(a), curves, rows)


def figure(deg, curves, rows):
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'Liberation Sans', 'DejaVu Sans'], 'font.size': 9, 'axes.linewidth': .8, 'pdf.fonttype': 42})
    blue, orange, grey = '#1f3a7a', '#c8620f', '#444444'
    fig = plt.figure(figsize=(6.5, 2.65)); ax = fig.add_axes([.085, .17, .47, .70])
    for coated, ls in ((True, '-'), (False, '--')):
        for v, col in zip(curves[coated], (orange, blue)): ax.plot(deg, 100 * v, ls, color=col, lw=1.6)
    ax.set(xlim=(0, 165), ylim=(0, 108), xlabel='Emission angle (deg)', ylabel='Transmission (%)', xticks=range(0, 161, 40), yticks=range(0, 101, 20)); ax.spines[['top', 'right']].set_visible(False)
    ax.text(122, 101.5, 'With coating', ha='center', weight='bold', color='#222222'); ax.text(4, 41, 'Without coating', weight='bold', color='#222222')
    ax.text(83, 65, 'TM', color=blue, weight='bold'); ax.text(83, 33, 'TE', color=orange, weight='bold')
    val = {r[0]: r[1:] for r in rows}
    fig.text(.01, .94, 'A', weight='bold', size=11); fig.text(.05, .94, 'Light transmitted by all eight surfaces', weight='bold'); fig.text(.62, .94, 'B', weight='bold', size=11); fig.text(.66, .94, 'Overall efficiency', weight='bold')
    for x, s, col in ((.80, 'π', blue), (.92, 'σ', orange)): fig.text(x, .78, s, ha='center', size=13, weight='bold', color=col)
    for y, lab, key, fmt in ((.53, 'Without\ncoating', 'no coating', '%.0f%%'), (.25, 'With\ncoating', 'MgF2', '%.1f%%')):
        fig.text(.64, y, lab, va='center', color=grey)
        for x, v, col in ((.80, val[key][0], blue), (.92, val[key][1], orange)): fig.text(x, y, fmt % (100 * v), ha='center', va='center', size=13, weight='bold', color=col)
    for ext in ('png', 'pdf'): fig.savefig(os.path.join(OUT, 'fig_S6_transmission.' + ext), dpi=600)
    plt.close(fig)


if __name__ == '__main__':
    main()
