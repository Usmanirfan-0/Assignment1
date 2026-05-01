% extracted from SYN.pdf: SYN065+1
% title: Pelletier Problem 36
fof(pel361, axiom, ! [X] : ? [Y] : big_f(X,Y)).
fof(pel362, axiom, ! [X] : ? [Y] : big_g(X,Y)).
fof(pel363, axiom, ! [X, Y] : ((big_f(X,Y) | big_g(X,Y))=> ! [Z] : ((big_f(Y,Z) | big_g(Y,Z))=>big_h(X,Z)))).
fof(pel36, conjecture, ! [X] : ? [Y] : big_h(X,Y)).
