% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((leq(X, Y) & leq(Y, Z)) => leq(X, Z))).
fof(ax2, axiom, leq(a, d)).
fof(ax3, axiom, leq(d, h)).
fof(med_trans_0028, conjecture, leq(a, h)).
