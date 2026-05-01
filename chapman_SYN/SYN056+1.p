% extracted from SYN.pdf: SYN056+1
% title: Pelletier Problem 26
fof(pel261, axiom, ? [X] : big_p(X)<=> ? [Y] : big_q(Y)).
fof(pel262, axiom, ! [X, Y] : ((big_p(X) & big_q(Y))=>(big_r(X)<=> big_s(Y)))).
fof(pel26, conjecture, ! [X] : (big_p(X)=>big_r(X))<=> ! [Y] : (big_q(Y)=>big_s(Y))).
