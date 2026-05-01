% extracted from SYN.pdf: SYN068+1
% title: Pelletier Problem 44
fof(pel441, axiom, ! [X] : (big_f(X)=>(? [Y] : (big_g(Y) & big_h(X,Y)) &? [Y1] : (big_g(Y1) & ~big_h(X,Y1))))).
fof(pel442, axiom, ? [X] : (big_j(X) &! [Y] : (big_g(Y)=>big_h(X,Y)))).
fof(pel44, conjecture, ? [X] : (big_j(X) & ~big_f(X))).
