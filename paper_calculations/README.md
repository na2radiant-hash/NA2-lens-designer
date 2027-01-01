# Calculations of the revised paper

The MATLAB script in `scripts/` designs the collector and checks it by ray tracing. The scripts in this folder test the
resulting lens further: reflection and absorption, coupling into a single-mode fiber, surface errors, emitters away from the
focus, and the effect of the glass on the emission rate (full-wave simulation).

The lens is the design of the paper in the glass OHARA S-LAH65VS (n = 1.8004 at 632.8 nm): four elements, eight surfaces,
inner radius 1 mm, full opening 34.9°. Its surfaces are in `lens_S-LAH65VS.csv` (x along the optical axis and distance from
the axis, in mm, emitter at the origin). π: dipole along the optical axis. σ: dipole that rotates around it.

| Script | Calculates | Paper | Main results |
|---|---|---|---|
| `make_lens.m` | the surfaces, with `scripts/lib/paper_sim` | | the three CSV files in this folder |
| `transmission.py` | light lost through the opening; Fresnel reflection with and without one layer of MgF₂; absorption; angles of incidence; other wavelengths | Eqs. 2–8, figs. S5, S6 | 99.8% (π) and 96.6% (σ) collected; overall 98.7% and 93.8% with the coating, 59% and 45% without |
| `fiber_coupling.py` | coupling into a single-mode fiber; figure errors; polishing ripple; dispersion | Eq. 9, Fig. 5 | 85.8% (π) and 90.3% (σ⁺) with an ideal polarization converter; 99% of the coupling needs random figure errors below λ/27 PV (23 nm) |
| `figure_errors_S3.m` | power outside the design envelope for surface errors of λ/2 PV | fig. S3 | at 1 m: 0.006% on average, 0.04% at worst |
| `several_emitters.py` | three-dimensional ray trace for an emitter away from the focus | fig. S7 | 390 µm from the focus: 99.7% of π and 95.6% of σ emission collected |
| `full_wave/first_element.py` | emission rate and light through the opening, finite differences (MEEP) | Fig. 4 | see below |
| `full_wave/first_element_fem.py` | the same emission rate with finite elements (NGSolve), as an independent check | | see below |
| `full_wave/shell_exact.py` | exact solution for a glass shell centered on the emitter | Fig. 4 | rate between 0.31 and 3.2 times the free-space value |

`lens.py` holds the glass data (dispersion and internal transmittance from the OHARA catalog of 1 July 2026) and the ray tracer
that the Python scripts share. Results are written to `outputs/`.

## Run

```
pip install -r requirements.txt
python transmission.py             # seconds
python fiber_coupling.py           # minutes; --quick uses a tenth of the random collectors
python several_emitters.py         # minutes
python full_wave/shell_exact.py 1 4.4 20
```

`make_lens.m` and `figure_errors_S3.m` run in MATLAB (base product). The CSV files are included, so the Python scripts do not
need MATLAB. MEEP is installed with `conda install -c conda-forge pymeep`, NGSolve with `pip install ngsolve`.

## Full-wave simulation

The full collector is too large for a full-wave simulation (inner radius about 1,600 wavelengths). The scripts therefore
simulate the first element, scaled down with its shape unchanged. The change of the emission rate oscillates with the size of
the element in wavelengths, so the table gives the largest change in a range of sizes or wavelengths.

| Inner radius (wavelengths) | Emission | MEEP: largest change | NGSolve: largest change |
|---|---|---|---|
| 4.4 | π | 2.3% | 2.5% |
| 4.4 | σ | 6.0% | 5.6% |
| 20 (625 to 641 nm) | π | 1.0% | |
| 20 (625 to 641 nm) | σ | 2.2% | |

At 4.4 wavelengths the range is ±6% (`--bandwidth .12 --points 121 --time 250 --resolution 40` in MEEP). The two codes agree in the size of the change; the oscillation in the finite-difference result is
shifted by about 0.3% in size, because its grid slows the light a little. With a quarter-wave layer of MgF₂ on both surfaces, the
change falls to about 0.1% for π and 0.2% for σ emission. At 4.4 wavelengths, 3.1% of π and 10.1% of σ emission leave the uncoated element
through the opening; ray tracing with Fresnel reflection gives 3.0% and 10.6%.

Checks: for a glass shell of one wavelength centered on the emitter, the exact change is +200.9%, and `first_element_fem.py --size 1
--shape shell` gives +201.2%. `first_element.py` approaches the exact curve as the grid gets finer (average difference 0.49 of the
free-space rate at 20 points per wavelength and 0.13 at 40, near the sharp resonances of the shell).

## Two models of the figure error

`figure_errors_S3.m` and the option `rings` in `fiber_coupling.py` use errors that are symmetric around the axis. The numbers in
the paper for fiber coupling use errors that vary in both directions of the surface (`maps`). Symmetric errors do more harm:
they would need up to λ/37 PV (17 nm) instead of λ/27 (23 nm).
