"""Gộp ba bản trang thẩm định (bảng 3.8) và kiểm schema tài liệu."""

from __future__ import annotations

import copy

import pytest

from app.modules.appraisal.enums import AppraisalAction as A
from app.modules.appraisal.services.page_merge import (
    DocError,
    canonical_doc,
    initial_section_node,
    merge,
    same_block,
    validate_doc,
)

S1, S2 = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"


def para(block_id: str, text: str, *, hidden: bool = False) -> dict:
    return {
        "type": "paragraph",
        "attrs": {"blockId": block_id, "hidden": hidden},
        "content": [{"type": "text", "text": text}],
    }


def doc(*nodes) -> dict:
    return {"type": "doc", "content": list(nodes)}


def run(base, theirs, mine, **kw):
    params = dict(
        active_section_ids=[S1, S2],
        removable_section_ids=[],
    )
    params.update(kw)
    return merge(base, theirs, mine, **params)


def ids(result) -> list[str]:
    return [n["attrs"]["blockId"] for n in result.doc["content"]]


def actions(result) -> list[tuple[str, A]]:
    return [(e.block_id, e.action) for e in result.events]


BASE = doc(initial_section_node(S1), initial_section_node(S2), para("a", "A0"))


def test_only_one_side_edits_takes_edited_version():
    theirs = copy.deepcopy(BASE)
    theirs["content"][2] = para("a", "A-theirs")
    r = run(BASE, theirs, copy.deepcopy(BASE))
    assert r.doc["content"][2]["content"][0]["text"] == "A-theirs" and r.events == []

    mine = copy.deepcopy(BASE)
    mine["content"][2] = para("a", "A-mine")
    r = run(BASE, copy.deepcopy(BASE), mine)
    assert r.doc["content"][2]["content"][0]["text"] == "A-mine"
    assert actions(r) == [("a", A.EDIT)] and r.conflicts == []


def test_both_add_new_blocks_keeps_both_and_inserts_after_predecessor():
    theirs = copy.deepcopy(BASE)
    theirs["content"].insert(1, para("t1", "T"))  # sau S1
    mine = copy.deepcopy(BASE)
    mine["content"].append(para("m1", "M"))
    r = run(BASE, theirs, mine)
    assert ids(r) == [S1, "t1", S2, "a", "m1"]  # t1 chèn ngay sau khối đứng trước nó trong theirs
    assert actions(r) == [("m1", A.CREATE)]


def edited(text: str, *, hidden: bool = False) -> dict:
    d = copy.deepcopy(BASE)
    d["content"][2] = para("a", text, hidden=hidden)
    return d


def state(result) -> tuple[str, bool]:
    node = result.doc["content"][2]
    return node["content"][0]["text"], node["attrs"]["hidden"]


def test_both_edit_same_block_asks_then_applies_choice():
    theirs, mine = edited("A-theirs"), edited("A-mine")
    r = run(BASE, theirs, mine)
    assert [(x.block_id, x.mine["content"][0]["text"], x.theirs["content"][0]["text"]) for x in r.conflicts] == [
        ("a", "A-mine", "A-theirs")
    ]
    for choice, text in (("MINE", "A-mine"), ("THEIRS", "A-theirs")):
        r = run(BASE, theirs, mine, resolutions={"a": choice})
        assert r.conflicts == [] and state(r) == (text, False) and actions(r) == [("a", A.RESOLVE_CONFLICT)]
        assert "conflict" not in r.doc["content"][2]["attrs"]


def test_same_edit_on_both_sides_is_not_a_conflict():
    both = copy.deepcopy(BASE)
    both["content"][2] = para("a", "same")
    r = run(BASE, both, copy.deepcopy(both))
    assert r.conflicts == []


def test_hide_vs_edit_asks_then_applies_choice():
    # Mình ẩn, bên kia sửa: chọn ẩn thì vẫn giữ phần sửa của bên kia bên trong
    theirs, mine = edited("A-theirs"), edited("A0", hidden=True)
    assert [x.block_id for x in run(BASE, theirs, mine).conflicts] == ["a"]
    assert state(run(BASE, theirs, mine, resolutions={"a": "MINE"})) == ("A-theirs", True)
    assert state(run(BASE, theirs, mine, resolutions={"a": "THEIRS"})) == ("A-theirs", False)

    # Bên kia ẩn, mình sửa
    theirs, mine = edited("A0", hidden=True), edited("A-mine")
    assert [x.block_id for x in run(BASE, theirs, mine).conflicts] == ["a"]
    assert state(run(BASE, theirs, mine, resolutions={"a": "MINE"})) == ("A-mine", False)
    assert state(run(BASE, theirs, mine, resolutions={"a": "THEIRS"})) == ("A0", True)


def test_other_side_deleted_block_i_edited_asks():
    theirs = copy.deepcopy(BASE)
    del theirs["content"][2]
    r = run(BASE, theirs, edited("A-mine"))
    assert [(x.block_id, x.theirs) for x in r.conflicts] == [("a", None)]
    r = run(BASE, theirs, edited("A-mine"), resolutions={"a": "MINE"})
    assert ids(r) == [S1, S2, "a"] and actions(r) == [("a", A.RESOLVE_CONFLICT)]
    r = run(BASE, theirs, edited("A-mine"), resolutions={"a": "THEIRS"})
    assert ids(r) == [S1, S2] and actions(r) == [("a", A.RESOLVE_CONFLICT)]
    # Mình không sửa khối đó: chấp nhận việc xóa, không hỏi
    r = run(BASE, theirs, copy.deepcopy(BASE))
    assert r.conflicts == [] and ids(r) == [S1, S2] and r.events == []


def test_resolution_without_conflict_is_ignored_and_legacy_attr_is_dropped():
    r = run(BASE, copy.deepcopy(BASE), edited("A-mine"), resolutions={"a": "THEIRS"})
    assert state(r) == ("A-mine", False) and actions(r) == [("a", A.EDIT)]

    legacy = copy.deepcopy(BASE)
    for node in legacy["content"]:
        node["attrs"]["conflict"] = None
    assert canonical_doc(legacy) == BASE
    r = run(legacy, copy.deepcopy(legacy), copy.deepcopy(BASE))
    assert r.doc == BASE and r.events == []
    assert same_block(legacy, BASE, "a") and not same_block(edited("x"), BASE, "a")
    assert same_block(BASE, BASE, "khong-co") and not same_block(doc(), BASE, "a")


def test_hide_and_unhide_events_without_conflict():
    mine = copy.deepcopy(BASE)
    mine["content"][2] = para("a", "A0", hidden=True)
    r = run(BASE, copy.deepcopy(BASE), mine)
    assert actions(r) == [("a", A.HIDE)] and r.doc["content"][2]["attrs"]["hidden"] is True

    hidden_base = copy.deepcopy(BASE)
    hidden_base["content"][2] = para("a", "A0", hidden=True)
    r = run(hidden_base, copy.deepcopy(hidden_base), copy.deepcopy(BASE))
    assert actions(r) == [("a", A.UNHIDE)]


def test_both_reorder_takes_savers_order_and_adds_missing_at_end():
    base = doc(initial_section_node(S1), initial_section_node(S2), para("a", "A"), para("b", "B"))
    theirs = doc(para("b", "B"), initial_section_node(S1), initial_section_node(S2), para("a", "A"))
    mine = doc(para("a", "A"), para("b", "B"), initial_section_node(S2), initial_section_node(S1))
    r = run(base, theirs, mine)
    assert ids(r) == ["a", "b", S2, S1]
    assert {b for b, act in actions(r) if act == A.MOVE}  # có ghi MOVE

    # Khối AI bị client xóa: server thêm lại ở cuối
    r = run(base, copy.deepcopy(base), doc(para("a", "A"), para("b", "B")))
    assert ids(r) == [S1, S2, "a", "b"] and r.events == []


def test_insertions_do_not_count_as_move():
    theirs = copy.deepcopy(BASE)
    theirs["content"].insert(0, para("t0", "T"))
    r = run(BASE, theirs, copy.deepcopy(BASE))
    assert ids(r)[0] == "t0" and r.events == []


def test_remove_deleted_section_from_page():
    base = doc(initial_section_node(S1), initial_section_node(S2))
    mine = doc(initial_section_node(S1))
    r = run(base, copy.deepcopy(base), mine, active_section_ids=[S1], removable_section_ids=[S2])
    assert ids(r) == [S1] and actions(r) == [(S2, A.REMOVE_FROM_PAGE)]
    # Section còn hiệu lực không gỡ được
    r = run(base, copy.deepcopy(base), mine, active_section_ids=[S1, S2])
    assert ids(r) == [S1, S2]


def test_user_deleted_block_stays_deleted_unless_other_side_edited_it():
    base = doc(initial_section_node(S1), para("a", "A"), para("b", "B"))
    mine = doc(initial_section_node(S1), para("a", "AB"))
    r = run(base, copy.deepcopy(base), mine, active_section_ids=[S1])
    assert ids(r) == [S1, "a"]
    # Bên kia đã sửa khối b thì giữ lại khối của bên kia
    theirs = doc(initial_section_node(S1), para("a", "A"), para("b", "B2"))
    r = run(base, theirs, mine, active_section_ids=[S1])
    assert ids(r) == [S1, "a", "b"]


def test_validate_doc_rejects_bad_input():
    good = doc(initial_section_node(S1), para("a", "x"))
    validate_doc(good, section_ids=[S1])

    def bad(d, match, **kw):
        with pytest.raises(DocError, match=match):
            validate_doc(d, section_ids=kw.get("sections", [S1]))

    bad({"type": "x"}, "dạng")
    bad(doc({"type": "paragraph", "content": []}), "blockId")
    bad(doc(para("a", "x"), para("a", "y")), "trùng")
    bad(doc({"type": "image", "attrs": {"blockId": "i"}}), "không được phép")
    bad(doc(initial_section_node(S2)), "không thuộc trang")
    bad(doc({"type": "heading", "attrs": {"blockId": "h", "level": 1}, "content": []}), "cấp 2")
    evil = para("a", "x")
    evil["content"][0]["marks"] = [{"type": "link", "attrs": {"href": "javascript:alert(1)"}}]
    bad(doc(evil), "Liên kết")
    evil["content"][0]["marks"] = [{"type": "highlight"}]
    bad(doc(evil), "Mark")
    bad(doc(para("a", "x" * (600 * 1024))), "quá lớn")
