#program base.
% Tag selected for the transformation
% @soft
a(X) :- b(X); _tag(soft,1).
% @soft trailing comments do not tag the next rule
% Atom tags are no rule tags
% @soft :: b(X)
b((1..2)).
% Blank lines and comments between tag and rule are ignored
% @soft("with arguments", X)
% some other comment
c :- _tag(soft,2).
% Tags that are not selected are ignored
% @other
d.
% Multiple selected tags on a single rule
% @hard
% @soft
% @soft
#false :- a(1); c; _tag(hard,3); _tag(soft,4).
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
{ _tag(soft,1); _tag(soft,2); _tag(hard,3); _tag(soft,4) }. % Choice rule to allow all tagged atoms to become assumptions (_tag)
