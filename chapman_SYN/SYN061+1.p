% extracted from SYN.pdf: SYN061+1
% title: Pelletier Problem 31
fof(pel311, axiom, ~? [X] : (big_f(X) & (big_g(X) | big_h(X)))).
fof(pel312, axiom, ? [X] : (big_i(X) & big_f(X))).
fof(pel313, axiom, ! [X] : (~big_h(X)=>big_j(X))).
fof(pel31, conjecture, ? [X] : (big_i(X) & big_j(X))).
