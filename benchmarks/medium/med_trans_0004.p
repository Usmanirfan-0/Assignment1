% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((r(X, Y) & r(Y, Z)) => r(X, Z))).
fof(ax2, axiom, r(a, e)).
fof(ax3, axiom, r(e, h)).
fof(med_trans_0004, conjecture, r(a, h)).
