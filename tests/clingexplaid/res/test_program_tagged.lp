% Tag selected for the transformation
% @soft
a(X) :- b(X). % @soft trailing comments do not tag the next rule

% Atom tags are no rule tags
% @soft :: b(X)
b(1..2).

% Blank lines and comments between tag and rule are ignored
% @soft("with arguments", X)

% some other comment
c.

% Tags that are not selected are ignored
% @other
d.

% Multiple selected tags on a single rule
% @hard
% @soft
% @soft
:- a(1), c.

%*
@soft block comments are ignored
*%
e.

% Tags only apply to rules
% @soft
#show a/1.
f.

% @softer
g.
