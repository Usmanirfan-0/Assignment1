% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((lt(X, Y) & lt(Y, Z)) => lt(X, Z))).
fof(ax2, axiom, lt(a, d)).
fof(ax3, axiom, lt(d, g)).
fof(med_trans_0025, conjecture, lt(a, g)).
