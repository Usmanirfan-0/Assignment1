% generator: scripts/gen_benchmarks.py
% bucket:    hard
% family:    steamroller
% expected:  valid
fof(ax1, axiom, ! [X] : (wolf(X) => animal(X))).
fof(ax2, axiom, ! [X] : (fox(X) => animal(X))).
fof(ax3, axiom, ! [X] : (bird(X) => animal(X))).
fof(ax4, axiom, wolf(w)).
fof(ax5, axiom, fox(f)).
fof(ax6, axiom, bird(b)).
fof(ax7, axiom, ! [X] : ! [Y] : ((wolf(X) & fox(Y)) => eats(X, Y))).
fof(hard_steam_0000, conjecture, ? [X] : ? [Y] : ((animal(X) & animal(Y)) & eats(X, Y))).
