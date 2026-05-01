% extracted from SYN.pdf: SYN066+1
% title: Pelletier Problem 37
fof(pel371, axiom, ! [Z] : ? [W] : ! [X] : ? [Y] : ((big_p(X,Z)=>big_p(Y,W)) & big_p(Y,Z) & (big_p(Y,W)=> ? [U] : big_q(U,W)))).
fof(pel372, axiom, ! [X, Z] : (~big_p(X,Z)=> ? [Y] : big_q(Y,Z))).
fof(pel373, axiom, ? [X, Y] : big_q(X,Y)=> ! [Z] : big_r(Z,Z)).
fof(pel37, conjecture, ! [X] : ? [Y] : big_r(X,Y)).
