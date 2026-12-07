"""Transformer for finding a MUS between tagged rules."""

import re
from collections.abc import Iterable, Sequence
from pathlib import Path
from typing import cast

import clingo
from clingo.ast import (
    AST,
    ASTType,
    CommentType,
    Literal,
    Location,
    Sign,
    SymbolicAtom,
    SymbolicTerm,
    Transformer,
    parse_files,
    parse_string,
)

from .constants import RULE_TAG_SIGNATURE

# Matches rule tags of the form `% @tag_name` or `% @tag_name(arguments)` and captures the tag name
_REGEX_RULE_TAG = re.compile(r"^\s*%\s*@(_*[a-z][A-Za-z0-9_']*)(?=[\s(]|$)")
# Separator used by atom tags of the form `% @tag_name :: atom : conditions` which do not tag rules
_ATOM_TAG_SEPARATOR = "::"
# Comment for tag choice rule
_COMMENT_TAG_CHOICE = "% Choice rule to allow all tagged atoms to become assumptions"


class TaggedRuleTransformer(Transformer):
    """
    Transformer that adds an auxiliary atom to the body of every rule that is tagged with one of the selected tags.

    A rule is tagged by a line comment of the form `% @tag_name` or `% @tag_name(arguments)` in front of it. As many
    tags as needed can be stacked in front of a rule, and blank lines or other comments between a tag and its rule
    are ignored. Only the name of a tag is used to select it, its arguments are ignored.

    Every tagged rule receives an atom `tag_signature(tag_name, id)` in its body. Additionally, a choice rule containing
    all generated auxiliary atoms is added, so they can be assumed. Assuming all of them as True retains the original
    program's reasoning, while dropping some of them disables the respective rules. This makes it possible to find a
    MUS between the tagged rules.
    """

    def __init__(self, tags: Iterable[str], tag_signature: str = RULE_TAG_SIGNATURE) -> None:
        """
        Construct a TaggedRuleTransformer for the given tags.

        Parameters
        ----------
        tags
            The names of the tags that select the rules to transform.
        tag_signature
            The signature to use for the auxiliary atoms.
        """
        self._tags = set(tags)
        self._tag_signature = tag_signature
        self._pending_tags: list[str] = []
        self._last_statement_line: tuple[str, int] | None = None
        self._n_emitted = 0

        self.tag_location_lookup: dict[clingo.Symbol, Location] = {}

    def visit_Comment(self, node: AST) -> AST:
        """Store the tag of a comment, if it is one of the selected tags, to add it to the next rule."""
        begin = cast(Location, node.location).begin
        if node.comment_type != CommentType.Line:
            return node
        if _ATOM_TAG_SEPARATOR in node.value:
            return node
        if (begin.filename, begin.line) == self._last_statement_line:
            # trailing comment behind a statement, which would otherwise tag the next rule
            return node

        match = _REGEX_RULE_TAG.match(node.value)
        if match is not None and match.group(1) in self._tags and match.group(1) not in self._pending_tags:
            self._pending_tags.append(match.group(1))
        return node

    def visit_Rule(self, node: AST) -> AST:
        """Add a tag_signature(tag_name, id) atom to the body of the rule for each of its selected tags."""
        if not self._pending_tags:
            return node

        body = list(node.body)
        for tag in self._pending_tags:
            symbol = clingo.Function(
                self._tag_signature,
                [clingo.Function(tag), clingo.Number(len(self.tag_location_lookup) + 1)],
            )
            self.tag_location_lookup[symbol] = node.location
            body.append(
                Literal(
                    location=node.location,
                    sign=Sign.NoSign,
                    atom=SymbolicAtom(SymbolicTerm(node.location, symbol)),
                )
            )
        self._pending_tags.clear()
        return node.update(body=body)

    def _transform(self, statement: AST) -> str:
        if statement.ast_type not in (ASTType.Comment, ASTType.Rule):
            # tags only apply to rules and are dropped if another statement is encountered first
            self._pending_tags.clear()
        transformed = str(self(statement))
        begin, end = statement.location.begin, statement.location.end
        is_implicit = (begin.line, begin.column) == (end.line, end.column)  # skip implicit `#program base.` statement
        if statement.ast_type != ASTType.Comment and not is_implicit:
            self._last_statement_line = (end.filename, end.line)
        return transformed

    def _finalize(self, out: list[str]) -> str:
        self._pending_tags.clear()
        self._last_statement_line = None
        new_symbols = list(self.tag_location_lookup)[self._n_emitted :]
        self._n_emitted = len(self.tag_location_lookup)
        if new_symbols:
            choices = "; ".join(str(symbol) for symbol in new_symbols)
            out.append(f"{{ {choices} }}. {_COMMENT_TAG_CHOICE} ({self._tag_signature})")
        return "\n".join(out)

    def parse_string(self, string: str) -> str:
        """Apply the transformer to the provided string."""
        out: list[str] = []
        parse_string(string, lambda stm: out.append(self._transform(stm)))
        return self._finalize(out)

    def parse_files(self, paths: Sequence[str | Path]) -> str:
        """Apply the transformer to the provided files."""
        out: list[str] = []
        parse_files([str(p) for p in paths], lambda stm: out.append(self._transform(stm)))
        return self._finalize(out)

    @property
    def assumptions(self) -> set[tuple[clingo.Symbol, bool]]:
        """Assumptions that enable all rules tagged so far, to be used for finding a MUS between them."""
        return {(symbol, True) for symbol in self.tag_location_lookup}
