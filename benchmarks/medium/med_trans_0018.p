% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((r(X, Y) & r(Y, Z)) => r(X, Z))).
fof(ax2, axiom, r(c, e)).
fof(ax3, axiom, r(e, h)).
fof(med_trans_0018, conjecture, r(c, h)).
