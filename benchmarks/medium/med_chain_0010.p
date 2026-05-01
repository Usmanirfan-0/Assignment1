% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    chain
% expected:  valid
fof(ax1, axiom, ! [X] : (p(X) => q(X))).
fof(ax2, axiom, ! [X] : (q(X) => r(X))).
fof(ax3, axiom, p(a)).
fof(med_chain_0010, conjecture, r(a)).
