% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((leq(X, Y) & leq(Y, Z)) => leq(X, Z))).
fof(ax2, axiom, leq(a, f)).
fof(ax3, axiom, leq(f, i)).
fof(med_trans_0017, conjecture, leq(a, i)).
