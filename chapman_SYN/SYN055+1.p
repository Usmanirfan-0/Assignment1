% extracted from SYN.pdf: SYN055+1
% title: Pelletier Problem 25
fof(pel251, axiom, ? [X] : big_p(X)).
fof(pel252, axiom, ! [X] : (big_f(X)=>(~big_g(X) & big_r(X)))).
fof(pel253, axiom, ! [X] : (big_p(X)=>(big_g(X) & big_f(X)))).
fof(pel254, axiom, ! [X] : (big_p(X)=>big_q(X)) |? [Z] : (big_p(Z) & big_r(Z))).
fof(pel25, conjecture, ? [X] : (big_q(X) & big_p(X))).
