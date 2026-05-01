% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((less(X, Y) & less(Y, Z)) => less(X, Z))).
fof(ax2, axiom, less(b, e)).
fof(ax3, axiom, less(e, i)).
fof(med_trans_0021, conjecture, less(b, i)).
