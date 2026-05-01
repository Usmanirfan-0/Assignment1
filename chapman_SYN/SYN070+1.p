% extracted from SYN.pdf: SYN070+1
% title: Pelletier Problem 46
fof(pel461, axiom, ! [X, Y] : ((big_f(X) & ((big_f(Y) & big_h(Y,X))=>big_g(Y)))=>big_g(X))).
fof(pel462, axiom, ? [X] : (big_f(X) & ~big_g(X))=> ? [X1] : (big_f(X1) & ~big_g(X1) &! [Y] : ((big_f(Y) & ~big_g(Y))=>big_j(X1,Y)))).
fof(pel463, axiom, ! [X, Y] : ((big_f(X) & big_f(Y) & big_h(X,Y))=> ~ big_j(Y,X))).
fof(pel46, conjecture, ! [X] : (big_f(X)=>big_g(X))).
