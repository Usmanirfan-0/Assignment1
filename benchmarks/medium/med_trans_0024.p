% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((r(X, Y) & r(Y, Z)) => r(X, Z))).
fof(ax2, axiom, r(c, d)).
fof(ax3, axiom, r(d, g)).
fof(med_trans_0024, conjecture, r(c, g)).
