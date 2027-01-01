function make_lens()
% MAKE_LENS  Builds the collector of the paper in OHARA S-LAH65VS with the design code of this repository and writes
% its eight surfaces to lens_S-LAH65VS.csv (400 points per surface, mm, emitter at the origin), and two lenses for comparison.
here = fileparts(mfilename('fullpath'));
addpath(fullfile(here, '..', 'scripts', 'lib', 'paper_sim'));
index = @(um) sqrt(1 + 1.76068422*um^2/(um^2 - 0.00853607198) + 0.414128906*um^2/(um^2 - 0.0301826383) + 1.33415439*um^2/(um^2 - 98.09421));
weights = struct('J_front', 10, 'k_shape', 0.8, 'base_w', 0.8, 'hardness_exp', 2.0, 'layer_exp', 1.2);
write_lens(fullfile(here, 'lens_S-LAH65VS.csv'), index(0.6328), 632.8, weights, 'front-loaded bending, the design of the paper');
write_lens(fullfile(here, 'lens_S-LAH65VS_780nm.csv'), index(0.78), 780, weights, 'design for 780 nm, used for several emitters (fig. S7)');
weights.J_front = 0;                                      % every surface bends a ray by one-eighth of its total
write_lens(fullfile(here, 'lens_S-LAH65VS_even_bending.csv'), index(0.6328), 632.8, weights, 'even bending, for comparison (fig. S4)');
end

function write_lens(file, n, nm, weights, note)
lens = sim_build_lens(struct('n2', n, 'layers', 8, 'design_rays', 400, 'fan_max_deg', 180 - asind(0.3), 'fan_eps_deg', 0), ...
                      struct('n1', 1, 'jump_size_du', 0.1, 'weights', weights));
fid = fopen(file, 'w');
fprintf(fid, '# OHARA S-LAH65VS, n = %.7f at %g nm; %s\n# surfaces 1-2, 3-4, 5-6, 7-8 enclose the glass elements; emitter at (0, 0)\nsurface,x_mm,r_mm\n', n, nm, note);
for j = 1:8
    fprintf(fid, '%d,%.9f,%.9f\n', [j * ones(400, 1), lens.final_lens{j}].');
end
fclose(fid);
printf_('%s: beam radius %.2f mm, length %.1f mm\n', file, max(lens.final_lens{8}(:, 2)), lens.final_lens{8}(1, 1));
end

function printf_(varargin)
fprintf(1, varargin{:});
end
