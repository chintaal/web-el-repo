"""Tests for the deterministic Included/Excluded chapter model."""

from app.modules.tb.api import chapters as chapters_api
from app.models.area import Area
from app.modules.tb.models.book import Book
from app.modules.tb.models.chapter import Chapter
from app.models.topic import Topic
from app.modules.tb.services.excluded_pages import get_excluded_pages


def _seed_book_with_outline(db_session):
    area = Area(name="Inclusion Area")
    topic = Topic(name="Inclusion Topic", area=area)
    book = Book(
        title="Inclusion Book",
        topic=topic,
        file_path="/tmp/inclusion-book.pdf",
        file_name="inclusion-book.pdf",
        total_pages=20,
        file_size=1,
    )
    db_session.add_all([area, topic, book])
    db_session.flush()

    parent = Chapter(
        book_id=book.id,
        title="Part One",
        start_page=1,
        end_page=10,
        level=0,
        order=0,
        confidence=1.0,
        source="manual",
        status="detected",
        page_count=10,
    )
    root_two = Chapter(
        book_id=book.id,
        title="Part Two",
        start_page=11,
        end_page=20,
        level=0,
        order=3,
        confidence=1.0,
        source="manual",
        status="detected",
        page_count=10,
    )
    db_session.add_all([parent, root_two])
    db_session.flush()

    child_one = Chapter(
        book_id=book.id,
        parent_id=parent.id,
        title="Section A",
        start_page=1,
        end_page=4,
        level=1,
        order=1,
        confidence=1.0,
        source="manual",
        status="detected",
        page_count=4,
    )
    child_two = Chapter(
        book_id=book.id,
        parent_id=parent.id,
        title="Section B",
        start_page=5,
        end_page=10,
        level=1,
        order=2,
        confidence=1.0,
        source="manual",
        status="detected",
        page_count=6,
    )
    db_session.add_all([child_one, child_two])
    db_session.commit()
    return book, parent, child_one, child_two, root_two


def _flatten_tree(nodes):
    for node in nodes:
        yield node
        yield from _flatten_tree(node.get("children", []))


def test_include_only_keeps_only_selected_subtrees(client, db_session):
    book, parent, child_one, child_two, root_two = _seed_book_with_outline(db_session)

    resp = client.put(
        "/chapters/include-only",
        json={"book_id": book.id, "chapter_ids": [child_two.id]},
    )

    assert resp.status_code == 200
    assert resp.json() == {"included": 1, "excluded": 3}

    tree = client.get(f"/chapters/tree/{book.id}")
    assert tree.status_code == 200
    by_id = {node["id"]: node for node in _flatten_tree(tree.json())}

    assert by_id[parent.id]["excluded"] is True
    assert by_id[child_one.id]["excluded"] is True
    assert by_id[child_two.id]["excluded"] is False
    assert by_id[root_two.id]["excluded"] is True


def test_excluded_pages_follow_the_most_specific_chapter_state(client, db_session):
    book, _, _, child_two, _ = _seed_book_with_outline(db_session)

    resp = client.put(
        "/chapters/include-only",
        json={"book_id": book.id, "chapter_ids": [child_two.id]},
    )
    assert resp.status_code == 200

    excluded_pages = get_excluded_pages(db_session, book.id)

    assert 1 in excluded_pages
    assert 4 in excluded_pages
    assert 5 not in excluded_pages
    assert 10 not in excluded_pages
    assert 11 in excluded_pages
    assert 20 in excluded_pages


def test_parent_split_clears_descendant_split_artifacts(
    client, db_session, monkeypatch, tmp_path
):
    book, parent, child_one, child_two, _ = _seed_book_with_outline(db_session)

    old_child_one = tmp_path / "child-one.pdf"
    old_child_two = tmp_path / "child-two.pdf"
    old_child_one.write_bytes(b"old child one")
    old_child_two.write_bytes(b"old child two")

    child_one.status = "split"
    child_one.split_file_path = str(old_child_one)
    child_two.status = "split"
    child_two.split_file_path = str(old_child_two)
    db_session.commit()

    new_parent_output = tmp_path / "parent.pdf"
    new_parent_output.write_bytes(b"new parent split")

    def fake_split(db, book_obj, chapter_ids, split_level):
        assert book_obj.id == book.id
        assert chapter_ids == [parent.id]
        assert split_level == 0

        parent_row = db.query(Chapter).filter(Chapter.id == parent.id).first()
        parent_row.status = "split"
        parent_row.split_file_path = str(new_parent_output)
        db.commit()
        return 1, str(tmp_path)

    monkeypatch.setattr(chapters_api.splitter, "split_chapters", fake_split)

    resp = client.post(
        "/chapters/split",
        json={"book_id": book.id, "chapter_ids": [parent.id], "split_level": 0},
    )

    assert resp.status_code == 200
    db_session.refresh(parent)
    db_session.refresh(child_one)
    db_session.refresh(child_two)

    assert parent.status == "split"
    assert parent.split_file_path == str(new_parent_output)

    assert child_one.status == "confirmed"
    assert child_one.split_file_path is None
    assert child_two.status == "confirmed"
    assert child_two.split_file_path is None
    assert not old_child_one.exists()
    assert not old_child_two.exists()
