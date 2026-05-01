% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((less(X, Y) & less(Y, Z)) => less(X, Z))).
fof(ax2, axiom, less(a, e)).
fof(ax3, axiom, less(e, g)).
fof(med_trans_0019, conjecture, less(a, g)).
