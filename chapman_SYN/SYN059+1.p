% extracted from SYN.pdf: SYN059+1
% title: Pelletier Problem 29
fof(pel291, axiom, ? [X] : big_f(X)).
fof(pel292, axiom, ? [Y] : big_g(Y)).
fof(pel29, conjecture, (! [X] : (big_f(X)=>big_h(X)) &! [U] : (big_g(U)=>big_j(U)))<=> ! [W, Y] : ((big_f(W) & big_g(Y))=>(big_h(W) & big_j(Y)))).
