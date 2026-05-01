% generator: scripts/gen_benchmarks.py
% bucket:    hard
% family:    long_chain
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((r(X, Y) & r(Y, Z)) => r(X, Z))).
fof(ax2, axiom, r(c0, c1)).
fof(ax3, axiom, r(c1, c2)).
fof(ax4, axiom, r(c2, c3)).
fof(ax5, axiom, r(c3, c4)).
fof(hard_chain4_0018, conjecture, r(c0, c4)).
