% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    symmetry
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : (rel(X, Y) => rel(Y, X))).
fof(ax2, axiom, rel(a, d)).
fof(med_sym_0000, conjecture, rel(d, a)).
