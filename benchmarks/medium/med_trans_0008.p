% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((leq(X, Y) & leq(Y, Z)) => leq(X, Z))).
fof(ax2, axiom, leq(b, e)).
fof(ax3, axiom, leq(e, g)).
fof(med_trans_0008, conjecture, leq(b, g)).
