% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((lt(X, Y) & lt(Y, Z)) => lt(X, Z))).
fof(ax2, axiom, lt(c, f)).
fof(ax3, axiom, lt(f, h)).
fof(med_trans_0010, conjecture, lt(c, h)).
