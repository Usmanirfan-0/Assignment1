% generator: scripts/gen_benchmarks.py
% bucket:    medium
% family:    quantifier_swap
% expected:  valid
fof(med_qswap_0025, conjecture, (? [X] : ! [Y] : p(X, Y) => ! [Y] : ? [X] : p(X, Y))).
