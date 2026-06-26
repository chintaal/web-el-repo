"""
Tests for the semantic unit classifier.
"""

import pytest
from app.modules.tb.services.semantic_classifier import (
    SemanticProfile,
    classify_unit,
    classify_units,
    _score_definition,
    _score_theorem,
    _score_proof,
    _score_example,
    _score_formula,
    _score_diagram,
    _score_comparison,
    _score_list,
    _score_code,
    _score_reference,
    _score_prose,
)


# ── SemanticProfile dataclass ────────────────────────────────────────

class TestSemanticProfile:
    def test_is_mixed_when_warning_set(self):
        p = SemanticProfile(semantic_type="prose", confidence=0.5, mixed_warning=True)
        assert p.is_mixed

    def test_is_mixed_when_multiple_secondaries(self):
        p = SemanticProfile(
            semantic_type="prose", confidence=0.5,
            secondary_types=["definition", "formula"],
        )
        assert p.is_mixed

    def test_not_mixed_single_secondary(self):
        p = SemanticProfile(
            semantic_type="definition", confidence=0.8,
            secondary_types=["formula"],
            mixed_warning=False,
        )
        assert not p.is_mixed

    def test_not_mixed_empty(self):
        p = SemanticProfile(semantic_type="prose", confidence=0.3)
        assert not p.is_mixed


# ── Individual scorer tests ──────────────────────────────────────────

class TestDefinitionScorer:
    def test_labeled_definition(self):
        text = "Definition 1.1: A group (G, ·) is a set G together with a binary operation."
        assert _score_definition(text, "Definition 1.1") >= 0.7

    def test_inline_definition(self):
        text = "A process is defined as a program in execution."
        assert _score_definition(text, "") >= 0.3

    def test_no_definition(self):
        text = "The CPU fetches the next instruction from memory."
        assert _score_definition(text, "") < 0.2


class TestTheoremScorer:
    def test_labeled_theorem(self):
        text = "Theorem 3.2: Every finite group has a unique identity element."
        assert _score_theorem(text, "Theorem 3.2") >= 0.7

    def test_lemma(self):
        text = "Lemma 5: If p divides ab, then p divides a or p divides b."
        assert _score_theorem(text, "Lemma 5") >= 0.7

    def test_no_theorem(self):
        text = "We now turn to the implementation details."
        assert _score_theorem(text, "") == 0.0


class TestProofScorer:
    def test_proof_with_qed(self):
        text = "Proof. Assume x > 0. Then x^2 > 0. □"
        assert _score_proof(text, "") >= 0.7

    def test_solution_label(self):
        text = "We solve this by substitution."
        assert _score_proof(text, "Solution") >= 0.3

    def test_no_proof(self):
        text = "Memory management is handled by the OS kernel."
        assert _score_proof(text, "") == 0.0


class TestExampleScorer:
    def test_labeled_example(self):
        text = "Example 2.4: Consider a system with three processes."
        assert _score_example(text, "Example 2.4") >= 0.7

    def test_inline_example(self):
        text = "For example, consider the case where n = 5."
        assert _score_example(text, "") >= 0.2

    def test_no_example(self):
        text = "The page table maps virtual to physical addresses."
        assert _score_example(text, "") == 0.0


class TestFormulaScorer:
    def test_math_symbols(self):
        text = "∑_{i=1}^{n} x_i = μ · n where α ≤ β"
        assert _score_formula(text, "") >= 0.3

    def test_equation(self):
        text = "f(x) = ax^2 + bx + c"
        assert _score_formula(text, "") > 0.0

    def test_no_formula(self):
        text = "The operating system manages hardware resources."
        assert _score_formula(text, "") < 0.1


class TestDiagramScorer:
    def test_figure_reference(self):
        text = "Figure 3.1 shows the process state diagram."
        assert _score_diagram(text, "") >= 0.5

    def test_table_reference(self):
        text = "Table 2 summarizes the comparison."
        assert _score_diagram(text, "") >= 0.4

    def test_no_diagram(self):
        text = "Deadlock can be described using a resource-allocation graph."
        assert _score_diagram(text, "") == 0.0


class TestComparisonScorer:
    def test_comparison_keywords(self):
        text = "The advantage of FCFS is simplicity. The disadvantage is the convoy effect. In contrast, SJF minimizes wait time."
        assert _score_comparison(text, "") >= 0.2

    def test_versus(self):
        text = "Paging vs. segmentation: a trade-off between internal and external fragmentation."
        assert _score_comparison(text, "") >= 0.2

    def test_no_comparison(self):
        text = "The scheduler selects the next process."
        assert _score_comparison(text, "") == 0.0


class TestListScorer:
    def test_bullet_list(self):
        text = "• First item\n• Second item\n• Third item\n• Fourth item"
        assert _score_list(text, "") >= 0.3

    def test_numbered_list(self):
        text = "1. Step one\n2. Step two\n3. Step three"
        assert _score_list(text, "") >= 0.3

    def test_no_list(self):
        text = "A single paragraph of flowing prose text without any list markers."
        assert _score_list(text, "") == 0.0


class TestCodeScorer:
    def test_code_block(self):
        text = "void *do_work(void *param) {\n    pthread_mutex_lock(&mutex);\n    printf(\"done\");\n    return NULL;\n}"
        assert _score_code(text, "") >= 0.2

    def test_algorithm_label(self):
        text = "Set count = 0. While count < n, increment count."
        assert _score_code(text, "Algorithm 1") >= 0.3

    def test_no_code(self):
        text = "Virtual memory separates logical from physical memory."
        assert _score_code(text, "") == 0.0


class TestReferenceScorer:
    def test_bibliography(self):
        text = "[Coffman et al. (1971)] E. G. Coffman, M. J. Elphick, and A. Shoshani, 'System Deadlocks', Computing Surveys, 1971."
        assert _score_reference(text, "") >= 0.3

    def test_no_reference(self):
        text = "The TLB miss rate depends on locality."
        assert _score_reference(text, "") == 0.0


class TestProseScorer:
    def test_narrative_prose(self):
        text = "The operating system provides an environment for execution. It is important to understand how processes communicate. Note that shared memory requires synchronization."
        assert _score_prose(text, "") >= 0.2

    def test_short_non_prose(self):
        text = "x = 5"
        assert _score_prose(text, "") < 0.3


# ── Full classifier tests ───────────────────────────────────────────

class TestClassifyUnit:
    def test_empty_text(self):
        p = classify_unit("")
        assert p.semantic_type == "prose"
        assert p.confidence == 0.0

    def test_definition(self):
        text = "Definition 1.1: A group (G, ·) is a set G together with a binary operation · that satisfies closure, associativity, identity, and inverse properties."
        p = classify_unit(text, label="Definition 1.1")
        assert p.semantic_type == "definition"
        assert p.confidence >= 0.5

    def test_theorem(self):
        text = "Theorem 3.2: Every continuous function on a closed interval attains its maximum and minimum values."
        p = classify_unit(text, label="Theorem 3.2")
        assert p.semantic_type == "theorem"
        assert p.confidence >= 0.5

    def test_proof(self):
        text = "Proof. Suppose for contradiction that x < 0. Then x^2 > 0, contradicting our assumption. □"
        p = classify_unit(text)
        assert p.semantic_type == "proof"
        assert p.confidence >= 0.5

    def test_example(self):
        text = "Example 5.1: Consider a system with three processes P1, P2, P3 sharing two resources."
        p = classify_unit(text, label="Example 5.1")
        assert p.semantic_type == "example"
        assert p.confidence >= 0.5

    def test_prose_default(self):
        text = "The operating system acts as an intermediary between the user and the hardware. It manages resources and provides services. The kernel is the core component."
        p = classify_unit(text)
        assert p.semantic_type == "prose"
        assert p.confidence >= 0.3

    def test_list_detection(self):
        text = "• Mutual exclusion\n• Hold and wait\n• No preemption\n• Circular wait"
        p = classify_unit(text)
        assert p.semantic_type == "list"

    def test_code_detection(self):
        text = "void *do_work(void *param) {\n    pthread_mutex_lock(&first_mutex);\n    pthread_mutex_lock(&second_mutex);\n    printf(\"Working\");\n    pthread_mutex_unlock(&second_mutex);\n    pthread_mutex_unlock(&first_mutex);\n    pthread_exit(0);\n}"
        p = classify_unit(text)
        assert p.semantic_type == "code"

    def test_mixed_content_warning(self):
        text = "Definition 1.1: A group is a set with an operation.\n\nExample 1.2: The integers under addition form a group.\n\nTheorem 1.3: Every group has a unique identity."
        p = classify_unit(text, label="Definition 1.1")
        # Should detect mixed content
        assert len(p.secondary_types) >= 1 or p.mixed_warning

    def test_heading_path_used_as_label(self):
        text = "A process is a program in execution. Each process has at least one thread."
        p = classify_unit(text, label="", heading_path="3.1 > Definition of Process")
        # Should pick up 'definition' from heading path
        assert "definition" in p.signals or p.semantic_type == "definition" or "definition" in p.secondary_types

    def test_reference_bibliography(self):
        text = "[Love (2010)] R. Love, Linux Kernel Development.\n[Coffman et al. (1971)] E. G. Coffman, System Deadlocks.\n[Silberschatz (2013)] A. Silberschatz, OS Concepts."
        p = classify_unit(text)
        assert p.semantic_type == "reference"

    def test_signals_populated(self):
        text = "Definition 1.1: A function is continuous if for every ε > 0 there exists δ > 0."
        p = classify_unit(text, label="Definition 1.1")
        assert len(p.signals) > 0
        assert "definition" in p.signals


# ── Batch classifier ────────────────────────────────────────────────

class TestClassifyUnits:
    def test_batch_classification(self):
        from app.modules.tb.services.auto_cutter_boundaries import StructuralUnit

        units = [
            StructuralUnit(
                page_start=1, y_start=0.1, page_end=1, y_end=0.3,
                unit_type="labeled_block", label="Definition 1.1",
                text="Definition 1.1: A set is a collection.",
                heading_path="1.1", confidence=0.8,
            ),
            StructuralUnit(
                page_start=1, y_start=0.3, page_end=1, y_end=0.5,
                unit_type="valley_split", label="",
                text="The scheduler maintains a ready queue of processes.",
                heading_path="1.1", confidence=0.6,
            ),
        ]
        profiles = classify_units(units)
        assert len(profiles) == 2
        assert profiles[0].semantic_type == "definition"
        assert profiles[1].semantic_type == "prose"
