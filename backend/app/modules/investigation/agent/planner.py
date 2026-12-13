"""Bước lập kế hoạch: sau khi đọc cẩm nang, model liệt kê các bước, số liệu và phép tính cần làm.

Kế hoạch là của model, rút ra từ cẩm nang đã đọc (không có luật nghiệp vụ nào viết cứng ở đây). Vòng lặp chỉ:
  1. Gọi model một lần (không gửi tool) để lập kế hoạch dạng JSON, lưu vào `state.plan_steps`.
  2. Sau mỗi lượt tool, nối một ghi chú tiến độ: các phép tính đã có kết quả và nhắc làm nốt phần còn lại.
  3. Khi model định kết luận mà số phép tính đã chạy ít hơn số phép tính trong kế hoạch, nhắc một lần.
"""

from __future__ import annotations

import json
import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.modules.investigation.agent.state import AgentState

PLANNING_TRIGGER_TOOLS = frozenset({"read_handbook"})
MAX_PLAN_STEPS = 10
MAX_PLAN_LOOKUPS = 4
PLAN_MAX_TOKENS = 2000

PLAN_PROMPT = """[LẬP KẾ HOẠCH THẨM ĐỊNH]
Dựa trên các mục CẨM NANG vừa đọc và câu hỏi của người dùng, lập kế hoạch thực hiện TRƯỚC khi tra cứu tiếp.
- Mỗi bước tương ứng một bước/quy tắc trong cẩm nang áp dụng cho câu hỏi; chỉ dùng công thức, ngưỡng có trong cẩm nang.
- Với mỗi bước nêu: số liệu đầu vào cần có và lấy từ đâu (tài liệu nào, CIC, T24), phép tính sẽ gọi `calculate` (để trống nếu bước không cần tính), ngưỡng hoặc mã quy tắc để so sánh.
- Ghi rõ ĐƠN VỊ của từng số liệu (đồng / tỷ đồng / lần / %), để khi tính không nhầm bậc.
- Thêm bước đối chiếu chéo khi cùng một số liệu xuất hiện ở nhiều nơi (ví dụ tổng các khoản có khớp tổng nêu trong tài liệu không).
- `tra_cuu`: gom số liệu còn thiếu theo NGUỒN thành tối đa 4 truy vấn (mỗi truy vấn hỏi nhiều số liệu của cùng một tài liệu), để gọi song song trong MỘT lượt. Bỏ qua số liệu đã có trong kết quả công cụ ở trên.
- Tối đa 10 bước, mỗi trường viết ngắn (dưới 20 từ).
Chỉ trả về JSON hợp lệ, không giải thích thêm:
{"steps": [{"buoc": "...", "muc_cam_nang": "M04 §2.1", "so_lieu": ["... (nguồn, đơn vị)"], "phep_tinh": "...", "nguong": "..."}],
 "tra_cuu": [{"cong_cu": "search_documents", "truy_van": "..."}]}"""

PLAN_EXECUTE_PROMPT = (
    "Thực hiện kế hoạch trên: gọi SONG SONG trong một lượt mọi truy vấn ở mục Tra cứu (không tách mỗi số liệu thành "
    "một lượt riêng), rồi gọi song song `calculate` cho TỪNG phép tính (không tính nhẩm). `doc_id` chỉ nhận UUID lấy "
    "từ kết quả công cụ; mã tài liệu trong cẩm nang (như B03, F01) không phải `doc_id`."
)

_JSON_BLOCK_RE = re.compile(r"\{.*\}", flags=re.DOTALL)
# Từng object phẳng (không lồng) - dùng để vớt các bước còn nguyên khi JSON bị cắt cụt
_FLAT_OBJECT_RE = re.compile(r"\{[^{}]*\}")


def _load_plan_json(raw: str) -> tuple[list[Any], list[Any]]:
    """`(steps, tra_cuu)` từ JSON đầy đủ; JSON hỏng/cắt cụt thì vớt từng object phẳng còn nguyên."""
    match = _JSON_BLOCK_RE.search(raw)
    if match is not None:
        try:
            data = json.loads(match.group(0))
        except (TypeError, ValueError):
            data = None
        if isinstance(data, dict) and isinstance(data.get("steps"), list):
            lookups = data.get("tra_cuu")
            return data["steps"], lookups if isinstance(lookups, list) else []
    steps: list[Any] = []
    lookups: list[Any] = []
    for obj_text in _FLAT_OBJECT_RE.findall(raw):
        try:
            obj = json.loads(obj_text)
        except (TypeError, ValueError):
            continue
        if isinstance(obj, dict) and "buoc" in obj:
            steps.append(obj)
        elif isinstance(obj, dict) and "truy_van" in obj:
            lookups.append(obj)
    return steps, lookups


def parse_plan(raw: str | None) -> list[dict[str, Any]] | None:
    """Đọc kế hoạch (chấp nhận bọc ```json, chấp nhận bị cắt cụt). Trả `None` nếu không có bước nào dùng được.

    Truy vấn gom theo nguồn (`tra_cuu`) được gắn vào bước đầu dưới khóa `tra_cuu` để `render_plan` in ra.
    """
    steps, lookups = _load_plan_json(raw or "")
    cleaned: list[dict[str, Any]] = []
    for step in steps[:MAX_PLAN_STEPS]:
        if not isinstance(step, dict):
            continue
        title = str(step.get("buoc") or "").strip()
        if not title:
            continue
        inputs = step.get("so_lieu")
        cleaned.append(
            {
                "buoc": title,
                "muc_cam_nang": str(step.get("muc_cam_nang") or "").strip(),
                "so_lieu": [str(x).strip() for x in inputs if str(x).strip()] if isinstance(inputs, list) else [],
                "phep_tinh": str(step.get("phep_tinh") or "").strip(),
                "nguong": str(step.get("nguong") or "").strip(),
            }
        )
    if not cleaned:
        return None
    queries = [
        {"cong_cu": str(x.get("cong_cu") or "search_documents").strip(), "truy_van": str(x["truy_van"]).strip()}
        for x in lookups
        if isinstance(x, dict) and str(x.get("truy_van") or "").strip()
    ][:MAX_PLAN_LOOKUPS]
    if queries:
        cleaned[0]["tra_cuu"] = queries
    return cleaned


def render_plan(steps: list[dict[str, Any]]) -> str:
    """Kế hoạch dạng danh sách để đặt vào hội thoại (gọn hơn JSON)."""
    lines = ["[KẾ HOẠCH THẨM ĐỊNH]"]
    for idx, step in enumerate(steps, start=1):
        ref = f" ({step['muc_cam_nang']})" if step.get("muc_cam_nang") else ""
        lines.append(f"{idx}. {step['buoc']}{ref}")
        if step.get("so_lieu"):
            lines.append("   - Số liệu: " + "; ".join(step["so_lieu"]))
        if step.get("phep_tinh"):
            lines.append(f"   - Tính: {step['phep_tinh']}")
        if step.get("nguong"):
            lines.append(f"   - So với: {step['nguong']}")
    queries = [q for s in steps for q in s.get("tra_cuu", [])]
    if queries:
        lines.append("Tra cứu (gọi song song trong một lượt):")
        lines.extend(f"- {q['cong_cu']}: {q['truy_van']}" for q in queries)
    return "\n".join(lines)


def planned_calculations(steps: list[dict[str, Any]] | None) -> int:
    return sum(1 for s in steps or [] if s.get("phep_tinh"))


def _format_result(value: float) -> str:
    if abs(value) >= 1000:
        return f"{value:,.0f}"
    return f"{value:,.4f}".rstrip("0").rstrip(".")


def build_progress_note(state: AgentState) -> str:
    """Ghi chú tiến độ nối sau mỗi lượt tool khi đã có kế hoạch."""
    planned = planned_calculations(state.plan_steps)
    done = state.calculations
    lines = [f"[TIẾN ĐỘ KẾ HOẠCH] Đã có {len(done)} kết quả `calculate` (kế hoạch có {planned} phép tính)."]
    for calc in done[-10:]:
        unit = f" {calc.unit}" if calc.unit else ""
        lines.append(f"- {calc.formula_name} = {_format_result(calc.result)}{unit}")
    lines.append(
        "Đối chiếu với [KẾ HOẠCH THẨM ĐỊNH] và làm tiếp các bước chưa có kết quả. Mọi con số trong kết luận phải lấy "
        "từ tài liệu hoặc từ kết quả `calculate`; kiểm tra đơn vị (đồng / tỷ đồng) trước khi nhập biến."
    )
    return "\n".join(lines)


def build_unfinished_plan_note(state: AgentState) -> str:
    planned = planned_calculations(state.plan_steps)
    return (
        f"[KẾ HOẠCH CHƯA XONG] Kế hoạch có {planned} phép tính nhưng mới có {len(state.calculations)} kết quả "
        "`calculate`. Hoàn thành các bước còn thiếu (gọi công cụ, `calculate`) rồi mới kết luận. Nếu một bước không "
        "thể làm vì thiếu số liệu thì kết luận ngay và ghi rõ bước đó thiếu gì."
    )


def should_remind_unfinished(state: AgentState) -> bool:
    """Nhắc một lần khi model kết luận lúc số phép tính đã chạy còn ít hơn kế hoạch."""
    if not state.plan_steps or state.plan_reminded:
        return False
    return len(state.calculations) < planned_calculations(state.plan_steps)
