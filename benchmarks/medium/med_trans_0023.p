% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    transitivity
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((lt(X, Y) & lt(Y, Z)) => lt(X, Z))).
fof(ax2, axiom, lt(b, f)).
fof(ax3, axiom, lt(f, i)).
fof(med_trans_0023, conjecture, lt(b, i)).
