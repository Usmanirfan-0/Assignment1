% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    symmetry
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : (r(X, Y) => r(Y, X))).
fof(ax2, axiom, r(b, d)).
fof(med_sym_0005, conjecture, r(d, b)).
