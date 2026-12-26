"""Gộp ba bản tài liệu trang thẩm định (mục 3.8 của đặc tả, 0.9 của kế hoạch). Hàm thuần, không đụng CSDL.

Chỉ xét **khối cấp cao nhất** (con trực tiếp của `doc`), nhận diện bằng `attrs.blockId`:
- `base`: bản người lưu đã mở; `theirs`: bản mới nhất trên server; `mine`: bản gửi lên.
- Trạng thái ẩn/hiện của khối nằm trong `attrs.hidden`.
- Xung đột không được ghi vào tài liệu: trả về `MergeResult.conflicts` để người đang lưu chọn, rồi gộp lại kèm `resolutions`.
- Khối AI (`appraisalSection`) không bao giờ xung đột nội dung; chỉ có ẩn/hiện và thứ tự.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from app.modules.appraisal.enums import AppraisalAction

SECTION_NODE = "appraisalSection"
CONCLUSION_NODE = "analystConclusion"
CONCLUSION_DECISIONS = frozenset({"", "APPROVE", "CONDITIONAL", "REJECT"})
USER_BLOCK_TYPES = frozenset(
    {"paragraph", "heading", "bulletList", "orderedList", "blockquote", "horizontalRule", CONCLUSION_NODE}
)
INNER_NODE_TYPES = frozenset({"text", "hardBreak", "listItem"}) | USER_BLOCK_TYPES
ALLOWED_MARKS = frozenset({"bold", "italic", "underline", "link"})
MAX_DOC_BYTES = 512 * 1024
MAX_DEPTH = 12
_LINK_PREFIXES = ("http://", "https://", "mailto:")


class DocError(ValueError):
    """Tài liệu trang không hợp lệ (backend trả 422)."""


@dataclass(slots=True)
class BlockEventSpec:
    block_id: str
    action: AppraisalAction
    content: dict[str, Any] | None = None


Choice = Literal["MINE", "THEIRS"]


@dataclass(slots=True)
class ConflictSpec:
    """Khối mà hai bên thay đổi khác nhau, cần người đang lưu chọn."""

    block_id: str
    mine: dict[str, Any]
    theirs: dict[str, Any] | None  # None: bên kia đã xóa khối


@dataclass(slots=True)
class MergeResult:
    """`conflicts` không rỗng thì `doc` và `events` chưa dùng được, không được lưu."""

    doc: dict[str, Any]
    conflicts: list[ConflictSpec] = field(default_factory=list)
    events: list[BlockEventSpec] = field(default_factory=list)

    @property
    def changed_block_ids(self) -> list[str]:
        return list(dict.fromkeys(e.block_id for e in self.events))


# ── Kiểm schema ──────────────────────────────────────────────────────────────


def _validate_node(node: Any, *, depth: int = 0) -> None:
    if not isinstance(node, dict) or not isinstance(node.get("type"), str):
        raise DocError("Node không hợp lệ")
    if depth > MAX_DEPTH:
        raise DocError("Tài liệu lồng quá sâu")
    if node["type"] not in INNER_NODE_TYPES:
        raise DocError(f"Loại node không được phép: {node['type']}")
    attrs = node.get("attrs") or {}
    if not isinstance(attrs, dict):
        raise DocError("attrs không hợp lệ")
    if node["type"] == "heading" and attrs.get("level") not in (2, 3):
        raise DocError("Tiêu đề chỉ nhận cấp 2 hoặc 3")
    if node["type"] == CONCLUSION_NODE:
        decision = attrs.get("decision")
        if decision is not None and (not isinstance(decision, str) or decision not in CONCLUSION_DECISIONS):
            raise DocError("Quyết định kết luận không hợp lệ")
        for key in ("amount", "term", "conditions", "rationale"):
            val = attrs.get(key)
            if val is not None and not isinstance(val, str):
                raise DocError(f"Thuộc tính {key} của khối kết luận không hợp lệ")
    for mark in node.get("marks") or []:
        if not isinstance(mark, dict) or mark.get("type") not in ALLOWED_MARKS:
            raise DocError("Mark không được phép")
        if mark["type"] == "link":
            href = str((mark.get("attrs") or {}).get("href", ""))
            if not href.lower().startswith(_LINK_PREFIXES):
                raise DocError("Liên kết chỉ nhận http, https hoặc mailto")
    if node["type"] == "text" and not isinstance(node.get("text"), str):
        raise DocError("Node text thiếu nội dung")
    content = node.get("content")
    if content is not None:
        if not isinstance(content, list):
            raise DocError("content không hợp lệ")
        for child in content:
            _validate_node(child, depth=depth + 1)


def validate_doc(doc: Any, *, section_ids: Iterable[str]) -> None:
    """Kiểm schema tài liệu gửi lên. `section_ids`: mọi section (kể cả đã xóa mềm) thuộc trang."""
    if not isinstance(doc, dict) or doc.get("type") != "doc" or not isinstance(doc.get("content", []), list):
        raise DocError("Tài liệu phải có dạng {type: doc, content: [...]}")
    if len(json.dumps(doc, ensure_ascii=False).encode()) > MAX_DOC_BYTES:
        raise DocError("Tài liệu quá lớn")
    allowed_sections = set(section_ids)
    seen: set[str] = set()
    for node in doc.get("content") or []:
        if not isinstance(node, dict) or not isinstance(node.get("type"), str):
            raise DocError("Khối không hợp lệ")
        attrs = node.get("attrs")
        block_id = attrs.get("blockId") if isinstance(attrs, dict) else None
        if not isinstance(block_id, str) or not 0 < len(block_id) <= 64:
            raise DocError("Mọi khối cấp cao nhất phải có blockId")
        if block_id in seen:
            raise DocError(f"blockId trùng: {block_id}")
        seen.add(block_id)
        if not isinstance(attrs.get("hidden", False), bool):
            raise DocError("hidden phải là boolean")
        if node["type"] == SECTION_NODE:
            if attrs.get("sectionId") != block_id or block_id not in allowed_sections:
                raise DocError("Khối section không thuộc trang này")
            continue
        if node["type"] not in USER_BLOCK_TYPES:
            raise DocError(f"Loại khối không được phép: {node['type']}")
        _validate_node(node)


# ── Gộp ──────────────────────────────────────────────────────────────────────


def canonical_doc(doc: dict[str, Any]) -> dict[str, Any]:
    """Bỏ thuộc tính `conflict` mà các phiên bản cũ còn ghi (luôn null), để so sánh và không lưu tiếp."""
    nodes = []
    for node in doc.get("content") or []:
        attrs = {k: v for k, v in node["attrs"].items() if k != "conflict"}
        nodes.append({**node, "attrs": attrs})
    return {"type": "doc", "content": nodes}


def _blocks(doc: dict[str, Any]) -> tuple[list[str], dict[str, dict[str, Any]]]:
    nodes = canonical_doc(doc)["content"]
    ids = [n["attrs"]["blockId"] for n in nodes]
    return ids, dict(zip(ids, nodes, strict=True))


def _hidden(node: dict[str, Any]) -> bool:
    return bool((node.get("attrs") or {}).get("hidden", False))


def _content(node: dict[str, Any]) -> dict[str, Any]:
    """Node bỏ `hidden`: dùng để so "đã sửa nội dung"."""
    attrs = {k: v for k, v in (node.get("attrs") or {}).items() if k != "hidden"}
    return {**node, "attrs": attrs}


def _compose(source: dict[str, Any], *, hidden: bool) -> dict[str, Any]:
    node = copy.deepcopy(source)
    node["attrs"] = {**(node.get("attrs") or {}), "hidden": hidden}
    return node


def same_block(a: dict[str, Any], b: dict[str, Any], block_id: str) -> bool:
    """Khối `block_id` ở hai tài liệu có cùng nội dung và trạng thái ẩn/hiện không (cùng vắng mặt cũng tính là giống)."""
    na, nb = _blocks(a)[1].get(block_id), _blocks(b)[1].get(block_id)
    if na is None or nb is None:
        return na is nb
    return _content(na) == _content(nb) and _hidden(na) == _hidden(nb)


def _lis_indices(values: Sequence[int]) -> set[int]:
    """Vị trí (trong `values`) của một dãy con tăng dài nhất."""
    tails: list[int] = []
    tail_pos: list[int] = []
    prev: list[int | None] = [None] * len(values)
    for i, v in enumerate(values):
        lo, hi = 0, len(tails)
        while lo < hi:
            mid = (lo + hi) // 2
            if tails[mid] < v:
                lo = mid + 1
            else:
                hi = mid
        if lo == len(tails):
            tails.append(v)
            tail_pos.append(i)
        else:
            tails[lo] = v
            tail_pos[lo] = i
        prev[i] = tail_pos[lo - 1] if lo > 0 else None
    out: set[int] = set()
    k = tail_pos[-1] if tail_pos else None
    while k is not None:
        out.add(k)
        k = prev[k]
    return out


def initial_section_node(section_id: str) -> dict[str, Any]:
    return {
        "type": SECTION_NODE,
        "attrs": {"blockId": section_id, "sectionId": section_id, "hidden": False},
    }


def merge(
    base: dict[str, Any],
    theirs: dict[str, Any],
    mine: dict[str, Any],
    *,
    active_section_ids: Sequence[str],
    removable_section_ids: Iterable[str],
    resolutions: Mapping[str, Choice] | None = None,
) -> MergeResult:
    """Gộp `mine` vào `theirs` theo bảng 3.8. Tài liệu đầu vào đã qua `validate_doc`.

    `resolutions`: lựa chọn của người lưu cho từng khối xung đột (block_id -> MINE/THEIRS).
    """
    choices = resolutions or {}
    removable = set(removable_section_ids)
    b_ids, b_map = _blocks(base)
    t_ids, t_map = _blocks(theirs)
    m_ids, m_map = _blocks(mine)
    result_nodes: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    events: list[BlockEventSpec] = []
    conflicts: list[ConflictSpec] = []

    for bid in m_ids:
        mine_node, theirs_node, base_node = m_map[bid], t_map.get(bid), b_map.get(bid)
        ai = mine_node["type"] == SECTION_NODE
        if theirs_node is None:
            if base_node is None:
                result_nodes[bid] = copy.deepcopy(mine_node)
                order.append(bid)
                if not ai:
                    events.append(BlockEventSpec(bid, AppraisalAction.CREATE, result_nodes[bid]))
                continue
            if ai or _content(mine_node) == _content(base_node):
                continue  # bên kia đã gỡ khối này khỏi trang, mình không sửa gì
            # Bên kia xóa, mình sửa
            choice = choices.get(bid)
            if choice is None:
                conflicts.append(ConflictSpec(bid, mine_node, None))
            elif choice == "MINE":
                result_nodes[bid] = copy.deepcopy(mine_node)
                order.append(bid)
                events.append(BlockEventSpec(bid, AppraisalAction.RESOLVE_CONFLICT, result_nodes[bid]))
            else:
                events.append(BlockEventSpec(bid, AppraisalAction.RESOLVE_CONFLICT))
            continue

        base_ref = base_node if base_node is not None else theirs_node
        m_edit = not ai and _content(mine_node) != _content(base_ref)
        t_edit = not ai and _content(theirs_node) != _content(base_ref)
        m_hid = _hidden(mine_node) != _hidden(base_ref)
        t_hid = _hidden(theirs_node) != _hidden(base_ref)

        hidden = _hidden(mine_node) if m_hid else (_hidden(theirs_node) if t_hid else _hidden(base_ref))
        both_edited = m_edit and t_edit and _content(mine_node) != _content(theirs_node)
        hide_over_edit = m_hid and _hidden(mine_node) and t_edit and not m_edit
        edit_over_hide = t_hid and _hidden(theirs_node) and m_edit
        resolved = False
        if both_edited or hide_over_edit or edit_over_hide:
            choice = choices.get(bid)
            if choice is None:
                conflicts.append(ConflictSpec(bid, mine_node, theirs_node))
            resolved = True
            if choice == "THEIRS":
                source, hidden = theirs_node, _hidden(theirs_node)
            else:
                # Mình chỉ ẩn khối: giữ phần sửa của bên kia bên trong khối đã ẩn
                source, hidden = (theirs_node if hide_over_edit else mine_node), _hidden(mine_node)
        else:
            source = theirs_node if ai or (t_edit and not m_edit) else mine_node

        node = _compose(source, hidden=hidden)
        result_nodes[bid] = node
        order.append(bid)

        if base_node is None:
            if not ai:
                events.append(BlockEventSpec(bid, AppraisalAction.CREATE, node))
            continue
        if resolved:
            events.append(BlockEventSpec(bid, AppraisalAction.RESOLVE_CONFLICT, node))
            continue
        if m_edit:
            events.append(BlockEventSpec(bid, AppraisalAction.EDIT, node))
        if _hidden(mine_node) != _hidden(base_node):
            events.append(
                BlockEventSpec(bid, AppraisalAction.HIDE if _hidden(mine_node) else AppraisalAction.UNHIDE)
            )

    # Khối base có mà mine không còn: chỉ "Gỡ khỏi trang" của section đã xóa mềm được chấp nhận
    intentionally_removed: set[str] = set()
    for bid in b_ids:
        if bid in m_map:
            continue
        node = b_map[bid]
        if node["type"] == SECTION_NODE and bid in removable:
            intentionally_removed.add(bid)
            events.append(BlockEventSpec(bid, AppraisalAction.REMOVE_FROM_PAGE))

    # Khối người dùng mà mine chủ động xóa (vd. Backspace gộp dòng) và bên kia chưa sửa từ base: chấp nhận xóa,
    # không chèn lại (nếu không, khối bị nhân đôi sau mỗi lần lưu)
    for bid in b_ids:
        if bid in m_map or bid not in t_map:
            continue
        base_node, theirs_node = b_map[bid], t_map[bid]
        if base_node["type"] != SECTION_NODE and _content(theirs_node) == _content(base_node):
            intentionally_removed.add(bid)

    # Khối chỉ có ở theirs (người khác thêm, hoặc mine lỡ xóa): chèn sau khối đứng trước nó trong theirs
    for index, bid in enumerate(t_ids):
        if bid in result_nodes or bid in intentionally_removed:
            continue
        node = copy.deepcopy(t_map[bid])
        position = 0 if index == 0 else len(order)
        for prev in reversed(t_ids[:index]):
            if prev in result_nodes:
                position = order.index(prev) + 1
                break
        result_nodes[bid] = node
        order.insert(position, bid)

    # Khối AI của section còn hiệu lực không được thiếu: server thêm lại
    for sid in active_section_ids:
        if sid not in result_nodes:
            result_nodes[sid] = initial_section_node(sid)
            order.append(sid)

    # MOVE: khối có trong base và mine nhưng nằm ngoài dãy con tăng dài nhất của thứ tự base
    base_index = {bid: i for i, bid in enumerate(b_ids)}
    common = [bid for bid in m_ids if bid in base_index and bid in t_map]
    stay = _lis_indices([base_index[bid] for bid in common])
    for i, bid in enumerate(common):
        if i not in stay:
            events.append(BlockEventSpec(bid, AppraisalAction.MOVE))

    doc = {"type": "doc", "content": [result_nodes[bid] for bid in order]}
    return MergeResult(doc=doc, conflicts=conflicts, events=events)
