% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    symmetry
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : (r(X, Y) => r(Y, X))).
fof(ax2, axiom, r(a, d)).
fof(med_sym_0009, conjecture, r(d, a)).
