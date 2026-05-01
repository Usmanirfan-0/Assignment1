% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    symmetry
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : (sym(X, Y) => sym(Y, X))).
fof(ax2, axiom, sym(b, c)).
fof(med_sym_0007, conjecture, sym(c, b)).
