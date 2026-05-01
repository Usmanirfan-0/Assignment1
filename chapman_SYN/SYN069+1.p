% extracted from SYN.pdf: SYN069+1
% title: Pelletier Problem 45
fof(pel451, axiom, ! [X] : ((big_f(X) &! [Y] : ((big_g(Y) & big_h(X,Y))=>big_j(X,Y)))=> ! [Y1] : (big_g(Y1) & big_h(X,Y1) & big_k(Y1)))).
fof(pel452, axiom, ~? [Y] : (big_l(Y) & big_k(Y))).
fof(pel453, axiom, ? [X] : (big_f(X) &! [Y] : (big_h(X,Y)=>big_l(Y)) &! [Y1] : ((big_g(Y1) & big_h(X,Y1))=>big_j(X,Y1)))).
fof(pel45, conjecture, ? [X] : (big_f(X) & ~? [Y] : (big_g(Y) & big_h(X,Y)))).
