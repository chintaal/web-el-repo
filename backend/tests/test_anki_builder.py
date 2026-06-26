import io
from pathlib import Path

from PIL import Image

from app.modules.tb.models.book import Book
from app.modules.tb.models.cut import Cut
from app.modules.tb.services.anki_builder import AnkiBuilder


def _make_cut(cut_id: int, section_type: str, order: int, **overrides) -> Cut:
    data = {
        "id": cut_id,
        "book_id": 1,
        "page_number": 1,
        "x": 0.0,
        "y": 0.0,
        "width": 1.0,
        "height": 0.1,
        "section_type": section_type,
        "section_order": order,
        "card_type": "basic",
        "front_text": None,
        "back_text": None,
        "tags": None,
        "label": None,
        "origin_module": "ankify",
        "extra_metadata": None,
        "version": 1,
        "absolute_y": None,
        "absolute_height": None,
    }
    data.update(overrides)
    return Cut(**data)


def _sample_png_bytes() -> bytes:
    img = Image.new("RGB", (500, 220), "white")
    for x in range(120, 380):
        for y in range(70, 150):
            img.putpixel((x, y), (20, 20, 20))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class _FakeDeck:
    def __init__(self, deck_id: int, name: str):
        self.deck_id = deck_id
        self.name = name
        self.notes = []

    def add_note(self, note):
        self.notes.append(note)


class _FakeNote:
    def __init__(self, model, fields):
        self.model = model
        self.fields = fields


class _FakePackage:
    def __init__(self, deck):
        self.deck = deck
        self.media_files = []

    def write_to_file(self, path: str):
        Path(path).write_bytes(b"fake-apkg")


def test_pair_cuts_into_cards_pairs_front_runs_one_to_one():
    builder = AnkiBuilder(pdf_processor=None)
    cuts = [
        _make_cut(1, "front", 0, front_text="Q1"),
        _make_cut(2, "front", 1, front_text="Q2"),
        _make_cut(3, "back", 2, back_text="A1"),
        _make_cut(4, "back", 3, back_text="A2"),
    ]

    cards = builder._pair_cuts_into_cards(cuts)

    assert len(cards) == 2
    assert [cut.id for cut in cards[0][0]] == [1]
    assert [cut.id for cut in cards[0][1]] == [3]
    assert [cut.id for cut in cards[1][0]] == [2]
    assert [cut.id for cut in cards[1][1]] == [4]


def test_pair_cuts_into_cards_keeps_extra_back_segments_on_latest_card():
    builder = AnkiBuilder(pdf_processor=None)
    cuts = [
        _make_cut(1, "front", 0, front_text="Q1"),
        _make_cut(2, "back", 1, back_text="A1"),
        _make_cut(3, "back", 2, back_text="A2"),
    ]

    cards = builder._pair_cuts_into_cards(cuts)

    assert len(cards) == 1
    assert [cut.id for cut in cards[0][0]] == [1]
    assert [cut.id for cut in cards[0][1]] == [2, 3]


def test_pair_cuts_into_cards_prefers_absolute_position_over_section_order():
    builder = AnkiBuilder(pdf_processor=None)
    cuts = [
        _make_cut(1, "front", 0, page_number=1, front_text="Q1", absolute_y=100.0),
        _make_cut(2, "back", 1, page_number=1, back_text="A1", absolute_y=220.0),
        # Page 2 intentionally has noisy section_order values; absolute_y still reflects
        # correct document order.
        _make_cut(3, "front", 1, page_number=2, front_text="Q2", absolute_y=980.0),
        _make_cut(4, "back", 0, page_number=2, back_text="A2", absolute_y=1120.0),
    ]

    cards = builder._pair_cuts_into_cards(cuts)

    assert len(cards) == 2
    assert [cut.id for cut in cards[0][0]] == [1]
    assert [cut.id for cut in cards[0][1]] == [2]
    assert [cut.id for cut in cards[1][0]] == [3]
    assert [cut.id for cut in cards[1][1]] == [4]


def test_generate_deck_exports_each_front_back_pair_as_its_own_note(
    monkeypatch, tmp_path
):
    book = Book(
        id=77,
        title="Export Pairing Test",
        file_path="/tmp/fake.pdf",
        file_name="fake.pdf",
        total_pages=1,
        file_size=1,
    )
    cuts = [
        _make_cut(101, "front", 0, book_id=book.id, front_text="Q1"),
        _make_cut(102, "front", 1, book_id=book.id, front_text="Q2"),
        _make_cut(103, "back", 2, book_id=book.id, back_text="A1"),
        _make_cut(104, "back", 3, book_id=book.id, back_text="A2"),
    ]

    captured: dict[str, object] = {}

    def fake_deck(deck_id: int, name: str):
        deck = _FakeDeck(deck_id, name)
        captured["deck"] = deck
        return deck

    def fake_package(deck):
        pkg = _FakePackage(deck)
        captured["package"] = pkg
        return pkg

    class _FakePDFProcessor:
        def extract_cut(self, *args, **kwargs):
            return _sample_png_bytes()

    class _FakeQuery:
        def __init__(self, items):
            self.items = items

        def filter(self, *args, **kwargs):
            return self

        def order_by(self, *args, **kwargs):
            return self

        def all(self):
            return list(self.items)

        def first(self):
            return self.items[0] if self.items else None

    class _FakeDB:
        def query(self, model):
            if model is Book:
                return _FakeQuery([book])
            if model is Cut:
                return _FakeQuery(cuts)
            raise AssertionError(f"Unexpected model: {model}")

    builder = AnkiBuilder(_FakePDFProcessor())
    style_calls: list[str] = []

    original_style = builder._style_card_image

    def style_spy(image_data: bytes, side: str) -> bytes:
        style_calls.append(side)
        return original_style(image_data, side)

    monkeypatch.setattr(builder, "_style_card_image", style_spy)
    monkeypatch.setattr("app.modules.tb.services.anki_builder.ensure_local", lambda path: Path(path))
    monkeypatch.setattr("app.modules.tb.services.excluded_pages.get_excluded_pages", lambda db, book_id: set())
    monkeypatch.setattr("app.modules.tb.services.anki_builder.genanki.Deck", fake_deck)
    monkeypatch.setattr("app.modules.tb.services.anki_builder.genanki.Note", _FakeNote)
    monkeypatch.setattr("app.modules.tb.services.anki_builder.genanki.Package", fake_package)

    output_path = tmp_path / "paired-export.apkg"
    builder.generate_deck(_FakeDB(), book.id, output_path=output_path)

    notes = captured["deck"].notes  # type: ignore[index]
    assert output_path.exists()
    assert len(notes) == 2
    assert [note.fields[1] for note in notes] == ["Q1", "Q2"]
    assert [note.fields[3] for note in notes] == ["A1", "A2"]
    assert style_calls == ["front", "back", "front", "back"]


def test_style_card_image_preserves_exact_cut_area_without_trimming(monkeypatch):
    builder = AnkiBuilder(pdf_processor=None)

    def fail_trim(_img):
        raise AssertionError("_trim_image_whitespace should not be called during export")

    monkeypatch.setattr(builder, "_trim_image_whitespace", fail_trim)

    source = Image.new("RGB", (320, 180), "white")
    for x in range(20, 300):
        for y in range(40, 140):
            source.putpixel((x, y), (12, 34, 56))

    buf = io.BytesIO()
    source.save(buf, format="PNG")
    styled = builder._style_card_image(buf.getvalue(), "front")

    assert isinstance(styled, bytes)
