% extracted from SYN.pdf: SYN076+1
% title: Pelletier Problem 53
fof(pel531, axiom, ? [X, Y] : (X!=Y & ! [Z] : (Z=X | Z=Y))).
fof(pel53, conjecture, ? [Z] : ! [X] : (? [W] : ! [Y] : (big_f(X,Y)<=>Y=W)<=>X=Z)<=> ? [W1] : ! [Y1] : (? [Z1] : ! [X1] : (big_f(X1,Y1)<=>X1=Z1)<=> Y1=W1)).
