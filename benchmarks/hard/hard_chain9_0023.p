% generator: scripts/gen_benchmarks.py
% bucket:    hard
% family:    long_chain
% expected:  valid
fof(ax1, axiom, ! [X] : ! [Y] : ! [Z] : ((r(X, Y) & r(Y, Z)) => r(X, Z))).
fof(ax2, axiom, r(c0, c1)).
fof(ax3, axiom, r(c1, c2)).
fof(ax4, axiom, r(c2, c3)).
fof(ax5, axiom, r(c3, c4)).
fof(ax6, axiom, r(c4, c5)).
fof(ax7, axiom, r(c5, c6)).
fof(ax8, axiom, r(c6, c7)).
fof(ax9, axiom, r(c7, c8)).
fof(ax10, axiom, r(c8, c9)).
fof(hard_chain9_0023, conjecture, r(c0, c9)).
