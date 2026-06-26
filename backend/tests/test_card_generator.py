"""
Tests for the semantic card generator.
"""

import pytest
from app.modules.tb.services.card_generator import (
    GeneratedCard,
    generate_card,
    generate_cards_for_cuts,
    _clean,
    _first_sentence,
    _extract_term,
    _extract_definition_body,
    _heading_topic,
    _truncate,
    _extract_list_items,
    _extract_figure_caption,
    _find_key_sentence,
    _extract_function_name,
)


# ── Helper tests ─────────────────────────────────────────────────────

class TestClean:
    def test_strips_page_numbers(self):
        assert "content" in _clean("content\n324\nmore content")

    def test_collapses_whitespace(self):
        assert "  " not in _clean("too   many    spaces")

    def test_collapses_newlines(self):
        result = _clean("para one\n\n\n\n\npara two")
        assert "\n\n\n" not in result


class TestFirstSentence:
    def test_extracts_sentence(self):
        text = "A process is a program in execution. It has a state."
        assert _first_sentence(text) == "A process is a program in execution."

    def test_no_period(self):
        text = "Just a fragment without punctuation at all really"
        result = _first_sentence(text)
        assert len(result) > 0 and len(result) <= 120


class TestExtractTerm:
    def test_definition_pattern(self):
        text = "Definition 1.1: A process is a program in execution."
        assert "process" in _extract_term(text, "Definition 1.1").lower()

    def test_inline_defined_as(self):
        text = "A deadlock is defined as a situation where processes wait indefinitely."
        assert "deadlock" in _extract_term(text, "").lower()

    def test_known_as(self):
        text = "A technique is known as demand paging."
        assert "technique" in _extract_term(text, "").lower()

    def test_no_term(self):
        text = "The CPU fetches the next instruction."
        assert _extract_term(text, "") == ""


class TestExtractDefinitionBody:
    def test_strips_label(self):
        text = "Definition 1.1: A group is a set with a binary operation."
        body = _extract_definition_body(text)
        assert body.startswith("A group")
        assert "Definition" not in body

    def test_no_label(self):
        text = "A group is a set with a binary operation."
        assert _extract_definition_body(text) == text


class TestHeadingTopic:
    def test_simple(self):
        assert _heading_topic("3.1 Process Creation") == "Process Creation"

    def test_nested_path(self):
        assert _heading_topic("3.1 Processes > 3.1.1 Process Creation") == "Process Creation"

    def test_empty(self):
        assert _heading_topic("") == ""

    def test_numbered(self):
        assert _heading_topic("9.3.2 FIFO Page Replacement") == "FIFO Page Replacement"


class TestTruncate:
    def test_short_text_unchanged(self):
        assert _truncate("short", 100) == "short"

    def test_truncates_at_sentence(self):
        text = "First sentence. Second sentence. Third sentence that is much longer than needed."
        result = _truncate(text, 40)
        assert result.endswith(".")
        assert len(result) <= 45  # Some margin

    def test_truncates_at_word(self):
        text = "a " * 100
        result = _truncate(text, 50)
        assert result.endswith("…")


class TestExtractListItems:
    def test_bullet_list(self):
        text = "Context\n• First item\n• Second item\n• Third item"
        items = _extract_list_items(text)
        assert len(items) >= 3

    def test_numbered_list(self):
        text = "1. Step one\n2. Step two\n3. Step three"
        items = _extract_list_items(text)
        assert len(items) >= 2

    def test_no_list(self):
        text = "Just a paragraph without any list markers."
        items = _extract_list_items(text)
        assert len(items) <= 1


class TestExtractFigureCaption:
    def test_figure_with_caption(self):
        text = "Figure 7.1: Resource-allocation graph."
        num, caption = _extract_figure_caption(text)
        assert num == "7.1"
        assert "Resource" in caption

    def test_no_figure(self):
        text = "Just regular text."
        num, caption = _extract_figure_caption(text)
        assert num == ""


class TestFindKeySentence:
    def test_picks_concept_sentence(self):
        text = (
            "Memory management is complex. "
            "A page table is a data structure used to map virtual to physical addresses. "
            "This mapping is critical for performance."
        )
        key = _find_key_sentence(text)
        assert "page table" in key.lower() or "map" in key.lower()

    def test_short_text(self):
        text = "Just one sentence."
        assert _find_key_sentence(text) == text


class TestExtractFunctionName:
    def test_void_function(self):
        assert _extract_function_name("void *do_work(void *param)") == "do_work"

    def test_def_function(self):
        assert _extract_function_name("def calculate_total():") == "calculate_total"

    def test_no_function(self):
        assert _extract_function_name("Just regular text.") == ""


# ── Type-specific generator tests ────────────────────────────────────

class TestGenDefinition:
    def test_with_term(self):
        text = "Definition 1.1: A process is a program in execution."
        card = generate_card(text, "definition", 0.8, label="Definition 1.1",
                             heading_path="3.1 Processes")
        assert "process" in card.front.lower() or "what" in card.front.lower()
        assert "program" in card.back.lower()
        assert card.semantic_type == "definition"

    def test_without_label(self):
        text = "A deadlock is defined as a situation where processes wait."
        card = generate_card(text, "definition", 0.6,
                             heading_path="7.1 Deadlocks")
        assert "deadlock" in card.front.lower() or "define" in card.front.lower()

    def test_fallback_to_topic(self):
        text = "This situation prevents any progress in the system."
        card = generate_card(text, "definition", 0.5,
                             heading_path="7.1 System Deadlocks")
        assert "deadlock" in card.front.lower() or "define" in card.front.lower()


class TestGenTheorem:
    def test_with_label(self):
        text = "Theorem 3.2: Every continuous function on [a,b] is bounded."
        card = generate_card(text, "theorem", 0.9, label="Theorem 3.2")
        assert "state" in card.front.lower()
        assert "bounded" in card.back.lower()
        assert card.semantic_type == "theorem"


class TestGenProof:
    def test_proof_card(self):
        text = "Proof. Assume x > 0. Then by the axiom of completeness, the supremum exists. Therefore the result follows. □"
        card = generate_card(text, "proof", 0.8,
                             heading_path="3.2 Supremum Property")
        assert "proof" in card.front.lower() or "outline" in card.front.lower()
        assert card.semantic_type == "proof"


class TestGenExample:
    def test_with_label(self):
        text = "Example 5.1: Consider a system with three processes P1, P2, P3."
        card = generate_card(text, "example", 0.7, label="Example 5.1")
        assert "example 5.1" in card.front.lower() or "illustrate" in card.front.lower()
        assert card.semantic_type == "example"


class TestGenFormula:
    def test_formula_card(self):
        text = "The effective access time is given by EAT = (1 - p) × ma + p × page_fault_time"
        card = generate_card(text, "formula", 0.6,
                             heading_path="9.2 Effective Access Time")
        assert "formula" in card.front.lower() or "effective access" in card.front.lower()
        assert card.semantic_type == "formula"


class TestGenDiagram:
    def test_with_figure_caption(self):
        text = "Figure 7.1: Resource-allocation graph.\nThe graph shows processes and resources."
        card = generate_card(text, "diagram", 0.7)
        assert "7.1" in card.front or "figure" in card.front.lower()
        assert "resource" in card.back.lower()

    def test_without_figure(self):
        text = "The diagram shows the state transitions."
        card = generate_card(text, "diagram", 0.5,
                             heading_path="3.1 Process States")
        assert "diagram" in card.front.lower() or "process states" in card.front.lower()


class TestGenList:
    def test_bullet_list(self):
        text = "Conditions for deadlock:\n• Mutual exclusion\n• Hold and wait\n• No preemption\n• Circular wait"
        card = generate_card(text, "list", 0.7,
                             heading_path="7.2 Necessary Conditions")
        assert "4" in card.front or "necessary conditions" in card.front.lower()
        assert "mutual exclusion" in card.back.lower()

    def test_list_has_bullets(self):
        text = "• First\n• Second\n• Third"
        card = generate_card(text, "list", 0.6)
        assert "•" in card.back


class TestGenComparison:
    def test_comparison(self):
        text = "Paging avoids external fragmentation. In contrast, segmentation provides logical separation."
        card = generate_card(text, "comparison", 0.5,
                             heading_path="8.3 Paging vs Segmentation")
        assert "differ" in card.front.lower() or "compare" in card.front.lower()


class TestGenCode:
    def test_with_function(self):
        text = "void *do_work(void *param) {\n    pthread_mutex_lock(&mutex);\n    printf(\"done\");\n}"
        card = generate_card(text, "code", 0.6)
        assert "do_work" in card.front
        assert card.semantic_type == "code"


class TestGenReference:
    def test_reference_tentative(self):
        text = "[Love (2010)] R. Love, Linux Kernel Development."
        card = generate_card(text, "reference", 0.4)
        assert card.tentative is True
        assert card.semantic_type == "reference"


class TestGenProse:
    def test_prose_with_heading(self):
        text = "A process is a program in execution. Each process has a process control block that stores its state. The PCB includes the program counter, registers, and memory limits."
        card = generate_card(text, "prose", 0.4,
                             heading_path="3.1.2 Process Control Block")
        assert "process control block" in card.front.lower() or "explain" in card.front.lower()
        assert len(card.back) > 20

    def test_prose_without_heading(self):
        text = "The kernel manages system resources. It provides an interface between hardware and applications."
        card = generate_card(text, "prose", 0.3)
        assert len(card.front) > 0
        assert len(card.back) > 0


# ── Edge cases and cross-cutting concerns ────────────────────────────

class TestEdgeCases:
    def test_empty_text(self):
        card = generate_card("", "definition", 0.5)
        assert card.tentative is True
        assert "empty" in card.generation_notes.lower()

    def test_whitespace_only(self):
        card = generate_card("   \n\n  ", "prose", 0.5)
        assert card.tentative is True

    def test_unknown_semantic_type_defaults_to_prose(self):
        card = generate_card("Some text here.", "unknown_type", 0.5)
        assert card.semantic_type == "prose"

    def test_low_confidence_marked_tentative(self):
        card = generate_card("Some content.", "prose", 0.2)
        assert card.tentative is True
        assert "low confidence" in card.generation_notes

    def test_mixed_content_noted(self):
        card = generate_card("Some content.", "definition", 0.7, mixed_content=True)
        assert "mixed content" in card.generation_notes

    def test_high_confidence_not_tentative(self):
        text = "Definition 1.1: A group is a set with a binary operation."
        card = generate_card(text, "definition", 0.9, label="Definition 1.1")
        assert card.tentative is False


# ── Batch card generation ────────────────────────────────────────────

class TestBatchGeneration:
    def test_only_back_cuts_processed(self):
        from dataclasses import dataclass, field
        from typing import List

        @dataclass
        class MockCut:
            section_type: str = "back"
            text_preview: str = "A process is a program in execution."
            semantic_type: str = "prose"
            semantic_confidence: float = 0.5
            mixed_content: bool = False
            label: str = ""
            heading_path: str = "3.1 Processes"

        cuts = [
            MockCut(section_type="front", text_preview="3.1 Processes"),
            MockCut(section_type="back"),
            MockCut(section_type="exclude"),
            MockCut(section_type="back"),
        ]
        results = generate_cards_for_cuts(cuts)
        assert len(results) == 2
        for cut, card in results:
            assert cut.section_type == "back"
            assert isinstance(card, GeneratedCard)

    def test_empty_list(self):
        results = generate_cards_for_cuts([])
        assert results == []
