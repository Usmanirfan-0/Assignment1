% extracted from SYN.pdf: SYN057+1
% title: Pelletier Problem 27
fof(pel271, axiom, ? [X] : (big_f(X) & ~big_g(X))).
fof(pel272, axiom, ! [X] : (big_f(X)=>big_h(X))).
fof(pel273, axiom, ! [X] : ((big_j(X) & big_i(X))=>big_f(X))).
fof(pel274, axiom, ? [X] : (big_h(X) & ~big_g(X))=> ! [X1] : (big_i(X1)=> ~ big_h(X1))).
fof(pel27, conjecture, ! [X] : (big_j(X)=> ~ big_i(X))).
