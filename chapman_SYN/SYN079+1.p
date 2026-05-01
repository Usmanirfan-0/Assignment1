% extracted from SYN.pdf: SYN079+1
% title: Pelletier Problem 57
fof(pel571, axiom, big_f(f(a,b),f(b,c))).
fof(pel572, axiom, big_f(f(b,c),f(a,c))).
fof(pel573, axiom, ! [X, Y, Z] : ((big_f(X,Y) & big_f(Y,Z))=>big_f(X,Z))).
fof(pel57, conjecture, big_f(f(a,b),f(a,c))).
