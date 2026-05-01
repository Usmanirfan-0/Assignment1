% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((less(X, Y) & less(Y, Z)) => less(X, Z))).
fof(ax2, axiom, less(b, f)).
fof(ax3, axiom, less(f, h)).
fof(med_trans_0011, conjecture, less(b, h)).
