% extracted from SYN.pdf: SYN058+1
% title: Pelletier Problem 28
fof(pel281, axiom, ! [X] : (big_p(X)=> ! [Z] : big_q(Z))).
fof(pel282, axiom, ! [X] : (big_q(X) | big_r(X))=> ? [X1] : (big_q(X1) & big_s(X1))).
fof(pel283, axiom, ? [X] : big_s(X)=> ! [X1] : (big_f(X1)=>big_g(X1))).
fof(pel28, conjecture, ! [X] : ((big_p(X) & big_f(X))=>big_g(X))).
