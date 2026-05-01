% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    symmetry
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : (sym(X, Y) => sym(Y, X))).
fof(ax2, axiom, sym(b, d)).
fof(med_sym_0011, conjecture, sym(d, b)).
