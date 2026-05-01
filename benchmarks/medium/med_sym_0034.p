% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    symmetry
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : (rel(X, Y) => rel(Y, X))).
fof(ax2, axiom, rel(a, c)).
fof(med_sym_0034, conjecture, rel(c, a)).
