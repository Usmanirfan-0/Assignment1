% extracted from SYN.pdf: SYN062+1
% title: Pelletier Problem 32
fof(pel321, axiom, ! [X] : ((big_f(X) & (big_g(X) | big_h(X)))=>big_i(X))).
fof(pel322, axiom, ! [X] : ((big_i(X) & big_h(X))=>big_j(X))).
fof(pel323, axiom, ! [X] : (big_k(X)=>big_h(X))).
fof(pel32, conjecture, ! [X] : ((big_f(X) & big_k(X))=>big_j(X))).
