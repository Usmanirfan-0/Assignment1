% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((leq(X, Y) & leq(Y, Z)) => leq(X, Z))).
fof(ax2, axiom, leq(c, f)).
fof(ax3, axiom, leq(f, h)).
fof(med_trans_0006, conjecture, leq(c, h)).
