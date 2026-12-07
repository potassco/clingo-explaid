"""Tests for the transformers package."""

from unittest import TestCase

import clingo

from clingexplaid.transformers import (
    ConstraintTransformer,
    FactTransformer,
    OptimizationRemover,
    RuleIDTransformer,
    RuleSplitter,
    TaggedRuleTransformer,
)
from clingexplaid.unsat import SubsetComputer

from .test_main import TEST_DIR, read_file


class TestTransformers(TestCase):
    """Test cases for transformers."""

    # RULE ID TRANSFORMER

    def test_rule_id_transformer(self) -> None:
        """Test the RuleIDTransformer's `parse_file` and `get_assumptions` methods."""
        program_path = TEST_DIR.joinpath("res/test_program.lp")
        program_path_transformed = TEST_DIR.joinpath("res/transformed_program_rule_ids.lp")
        rt = RuleIDTransformer()
        result = rt.parse_file(program_path)
        self.assertEqual(result.strip(), read_file(program_path_transformed).strip())
        assumptions = {
            (clingo.parse_term(s), True)
            for s in [
                "_rule(1)",
                "_rule(2)",
                "_rule(3)",
                "_rule(4)",
                "_rule(5)",
                "_rule(6)",
                "_rule(7)",
            ]
        }
        self.assertEqual(assumptions, rt.get_assumptions())

    # CONSTRAINT TRANSFORMER

    def test_constraint_transformer(self) -> None:
        """Test the ConstraintTransformer's `parse_file` method."""
        program_path = TEST_DIR.joinpath("res/test_program_constraints.lp")
        program_path_transformed = TEST_DIR.joinpath("res/transformed_program_constraints.lp")
        ct = ConstraintTransformer(constraint_head_symbol="unsat")
        result = ct.parse_files([program_path])
        self.assertEqual(result.strip(), read_file(program_path_transformed).strip())

    def test_constraint_transformer_include_id(self) -> None:
        """Test the ConstraintTransformer's `parse_file` method."""
        program_path = TEST_DIR.joinpath("res/test_program_constraints.lp")
        program_path_transformed = TEST_DIR.joinpath("res/transformed_program_constraints_id.lp")
        ct = ConstraintTransformer(constraint_head_symbol="unsat", include_id=True)
        with open(program_path, "r", encoding="utf-8") as f:
            result = ct.parse_string(f.read())
        self.assertEqual(result.strip(), read_file(program_path_transformed).strip())

    # TAGGED RULE TRANSFORMER

    def test_tagged_rule_transformer(self) -> None:
        """Test the TaggedRuleTransformer's `parse_files` method and `assumptions` property."""
        program_path = TEST_DIR.joinpath("res/test_program_tagged.lp")
        program_path_transformed = TEST_DIR.joinpath("res/transformed_program_tagged.lp")
        tt = TaggedRuleTransformer(tags=["soft", "hard"])
        result = tt.parse_files([program_path])
        self.assertEqual(result.strip(), read_file(program_path_transformed).strip())
        assumptions = {
            (clingo.parse_term(s), True) for s in ["_tag(soft,1)", "_tag(soft,2)", "_tag(hard,3)", "_tag(soft,4)"]
        }
        self.assertEqual(assumptions, tt.assumptions)
        self.assertEqual(
            {str(symbol): location.begin.line for symbol, location in tt.tag_location_lookup.items()},
            {"_tag(soft,1)": 3, "_tag(soft,2)": 13, "_tag(hard,3)": 23, "_tag(soft,4)": 23},
        )

    def test_tagged_rule_transformer_no_tagged_rules(self) -> None:
        """Test that the TaggedRuleTransformer doesn't add a choice rule if no rule is tagged."""
        tt = TaggedRuleTransformer(tags=["soft"], tag_signature="_aux")
        result = tt.parse_string("% @other\na.\n% @soft\n")
        self.assertEqual(result, "#program base.\n% @other\na.\n% @soft")
        self.assertEqual(tt.assumptions, set())

    def test_tagged_rule_transformer_multiple_calls(self) -> None:
        """Test that the TaggedRuleTransformer continues its ids and only adds new atoms to the choice rule."""
        tt = TaggedRuleTransformer(tags=["soft"], tag_signature="_aux")
        result = tt.parse_string("  % @soft\na.\n% @soft")
        self.assertEqual(
            result,
            "#program base.\n% @soft\na :- _aux(soft,1).\n% @soft\n"
            "{ _aux(soft,1) }. % Choice rule to allow all tagged atoms to become assumptions (_aux)",
        )
        result = tt.parse_string("b.\n% @soft\nc.")
        self.assertEqual(
            result,
            "#program base.\nb.\n% @soft\nc :- _aux(soft,2).\n"
            "{ _aux(soft,2) }. % Choice rule to allow all tagged atoms to become assumptions (_aux)",
        )
        self.assertEqual({str(symbol) for symbol, _ in tt.assumptions}, {"_aux(soft,1)", "_aux(soft,2)"})

    def test_tagged_rule_transformer_mus(self) -> None:
        """Test finding a MUS between the rules tagged by the TaggedRuleTransformer."""
        program = """
        % @soft
        a(1..2).
        % @soft
        b(X) :- a(X).
        % @soft
        c.
        % @soft
        :- b(1).
        """
        tt = TaggedRuleTransformer(tags=["soft"])
        control = clingo.Control()
        control.add("base", [], tt.parse_string(program))
        control.ground([("base", [])])
        mus = SubsetComputer(control, tt.assumptions).mus()
        self.assertEqual(mus.symbol_strings, {"_tag(soft,1)", "_tag(soft,2)", "_tag(soft,4)"})

    # RULE SPLITTER

    def test_rule_splitter(self) -> None:
        """Test the RuleSplitter's `parse_file` method."""
        program_path = TEST_DIR.joinpath("res/test_program_rules.lp")
        program_path_transformed = TEST_DIR.joinpath("res/transformed_program_rules_split.lp")
        rs = RuleSplitter()
        result = rs.parse_file(program_path)
        self.assertEqual(result.strip(), read_file(program_path_transformed).strip())

    # OPTIMIZATION REMOVER

    def test_optimization_remover(self) -> None:
        """Test the OptimizationRemover's `parse_file` and `parse_string_method` method."""
        program_path = TEST_DIR.joinpath("res/test_program_optimization.lp")
        program_path_transformed = TEST_DIR.joinpath("res/transformed_program_optimization.lp")
        optrm = OptimizationRemover()
        result_files = optrm.parse_files([program_path])
        with open(program_path, "r", encoding="utf-8") as f:
            result_string = optrm.parse_string(f.read())
        self.assertEqual(result_files.strip(), read_file(program_path_transformed).strip())
        self.assertEqual(result_files.strip(), result_string.strip())

    # FACT TRANSFORMER

    def test_fact_transformer(self) -> None:
        """Test the FactTransformer's `parse_files` and `parse_string_method` method."""
        program_path = TEST_DIR.joinpath("res/test_program.lp")
        program_path_transformed = TEST_DIR.joinpath("res/transformed_program_facts.lp")
        ft = FactTransformer(signatures={("a", 1), ("d", 1), ("e", 1)})
        result_files = ft.parse_files([program_path])
        with open(program_path, "r", encoding="utf-8") as f:
            result_string = ft.parse_string(f.read())
        self.assertEqual(result_files.strip(), read_file(program_path_transformed).strip())
        self.assertEqual(result_files.strip(), result_string.strip())
