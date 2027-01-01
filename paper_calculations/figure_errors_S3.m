function figure_errors_S3(name, n_trials, corr_len, n_rays)
% FIGURE_ERRORS_S3  Data of fig. S3B: power outside the design envelope against distance, for a random figure error of
% lambda/2 peak-to-valley on every surface, and for a lambda/4 offset between the two parts of element 1.
% Uses sim_build_lens.m and sim_tolerance.m of this repository, unchanged, with the lens of the paper in OHARA S-LAH65VS.
%   figure_errors_S3                                       the figure: 100 random lenses, about 10 minutes
%   figure_errors_S3('test', 2, 5, 4001)                   quick test
% The figure was calculated in Octave 8.4. MATLAB draws other random surfaces from the same seed, so the curves differ within
% the scatter of 100 lenses.
if nargin < 1, name = 'figure_errors_S3'; end
if nargin < 2, n_trials = 100; end
if nargin < 3, corr_len = [0.5 1 2 5]; end
if nargin < 4, n_rays = 40001; end
here = fileparts(mfilename('fullpath')); addpath(fullfile(here, '..', 'scripts', 'lib', 'paper_sim'));
if ~exist(fullfile(here, 'outputs'), 'dir'), mkdir(fullfile(here, 'outputs')); end
index = @(um) sqrt(1 + 1.76068422*um^2/(um^2 - 0.00853607198) + 0.414128906*um^2/(um^2 - 0.0301826383) + 1.33415439*um^2/(um^2 - 98.09421));
T = struct('enable', true, 'n2', index(0.6328), 'layers', 8, 'design_rays', 400, 'fan_max_deg', 180 - asind(0.3), 'fan_eps_deg', 0, 'lambda_nm', 632.8, ...
    'surface_pv_waves', 0.5, 'align_waves', 0.25, 'align_sweep_waves', [1/16 1/8 1/4 1/2 1], 'cut_x_mm', -1.70, 'corr_len_mm', corr_len, ...
    'distances_m', [0.1 1], 'dist_grid_m', logspace(-1.5, 0.5, 25), 'n_trials', n_trials, 'n_rays', n_rays, 'emitter', 'dipole', 'seed', 1);
C = struct('n1', 1, 'jump_size_du', 0.1, 'weights', struct('J_front', 10, 'k_shape', 0.8, 'base_w', 0.8, 'hardness_exp', 2.0, 'layer_exp', 1.2));
R = sim_tolerance(sim_build_lens(T, C), T);
fid = fopen(fullfile(here, 'outputs', [name '.csv']), 'w');
fprintf(fid, 'correlation_length_mm,distance_m,mean_loss,worst_loss\n');
for k = 1:numel(corr_len)
    fprintf(fid, '%g,%.5f,%.8f,%.8f\n', [corr_len(k) * ones(1, 25); T.dist_grid_m(:).'; R.mc(k).curve_mean(:).'; R.mc(k).curve_max(:).']);
end
fclose(fid);
end
