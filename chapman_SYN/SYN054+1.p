% extracted from SYN.pdf: SYN054+1
% title: Pelletier Problem 24
fof(pel241, axiom, ~? [X] : (big_s(X) & big_q(X))).
fof(pel242, axiom, ! [X] : (big_p(X)=>(big_q(X) | big_r(X)))).
fof(pel243, axiom, ~? [X] : big_p(X)=> ? [Y] : big_q(Y)).
fof(pel244, axiom, ! [X] : ((big_q(X) | big_r(X))=>big_s(X))).
fof(pel24, conjecture, ? [X] : (big_p(X) & big_r(X))).
