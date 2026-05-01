% extracted from SYN.pdf: SYN060+1
% title: Pelletier Problem 30
fof(pel301, axiom, ! [X] : ((big_f(X) | big_g(X))=> ~ big_h(X))).
fof(pel302, axiom, ! [X] : ((big_g(X)=> ~ big_i(X))=>(big_f(X) & big_h(X)))).
fof(pel30, conjecture, ! [X] : big_i(X)).
