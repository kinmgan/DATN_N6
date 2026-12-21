"""Công cụ `calculate` — Tính toán biểu thức toán học / tài chính an toàn bằng cây cú pháp AST."""

from __future__ import annotations

import ast
import math
import re
from collections.abc import Callable
from typing import Any

from app.modules.investigation.tools.base_tool import BaseTool, ToolResult


def _safe_sum(*args: Any) -> float:
    if len(args) == 1 and isinstance(args[0], (list, tuple)):
        return float(sum(args[0]))
    return float(sum(args))


def _safe_min(*args: Any) -> float:
    if len(args) == 1 and isinstance(args[0], (list, tuple)):
        return float(min(args[0]))
    return float(min(args))


def _safe_max(*args: Any) -> float:
    if len(args) == 1 and isinstance(args[0], (list, tuple)):
        return float(max(args[0]))
    return float(max(args))


def _safe_round(number: float, ndigits: float | int | None = None) -> float:
    if ndigits is None:
        return float(round(number))
    return float(round(number, int(ndigits)))


ALLOWED_FUNCTIONS: dict[str, Callable[..., Any]] = {
    "abs": abs,
    "round": _safe_round,
    "min": _safe_min,
    "max": _safe_max,
    "sum": _safe_sum,
}

MAX_EXPONENT = 1000


# Số viết kiểu Việt Nam có từ 2 nhóm nghìn trở lên ("1.367.856.007.665", "1.234.567,89"): không thể là số thập
# phân Python nên đổi được chắc chắn. Một nhóm ("1.234") thì mơ hồ, giữ nguyên.
_VN_GROUPED_RE = re.compile(r"(?<![\w.,])\d{1,3}(?:\.\d{3}){2,}(?:,\d+)?(?![\w.])")


def normalize_vn_numbers(expression: str) -> str:
    """Đổi số nhóm nghìn bằng dấu chấm sang số Python để biểu thức không hỏng cú pháp."""
    return _VN_GROUPED_RE.sub(lambda m: m.group(0).replace(".", "").replace(",", "."), expression)


class SafeExpressionError(ValueError):
    """Lỗi biểu thức không hợp lệ hoặc không an toàn khi tính toán."""


def find_unused_variables(expression: str, variables: dict[str, float]) -> list[str]:
    """Biến đã khai báo nhưng biểu thức không dùng, cả theo tên lẫn theo giá trị.

    Bắt lỗi chép nhầm số: khai báo biến của kỳ này nhưng biểu thức lại gõ số của kỳ khác.
    Biểu thức hỏng cú pháp trả rỗng (để `evaluate_safe_expression` báo lỗi cú pháp như cũ).
    """
    if not variables:
        return []
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError:
        return []
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    literals = [
        float(n.value)
        for n in ast.walk(tree)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool)
    ]

    def _in_literals(value: float) -> bool:
        return any(math.isclose(value, lit, rel_tol=1e-9, abs_tol=1e-9) for lit in literals)

    return [k for k, v in variables.items() if k not in names and not _in_literals(v)]


def evaluate_safe_expression(expression: str, variables: dict[str, float]) -> float:
    """Phân tích và tính giá trị biểu thức toán học an toàn qua `ast.parse(mode='eval')`."""
    try:
        tree = ast.parse(expression, mode="eval")
    except SyntaxError as exc:
        raise SafeExpressionError(
            f"Lỗi cú pháp biểu thức '{expression}': {exc.msg}. "
            "Chỉ truyền DUY NHẤT 1 biểu thức toán học Python thuần túy (VD: 'a / b'), "
            "không chứa chữ tiếng Việt như 'và'; nếu cần tính nhiều chỉ tiêu hãy gọi 'calculate' nhiều lần."
        ) from exc

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)

        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise SafeExpressionError(
                    f"Hằng số không hợp lệ: {node.value!r}. Chỉ cho phép số thực hoặc số nguyên."
                )
            return float(node.value)

        if isinstance(node, ast.Name):
            if node.id not in variables:
                available = ", ".join(sorted(variables.keys())) if variables else "(trống)"
                raise SafeExpressionError(
                    f"Biến '{node.id}' chưa được khai báo trong 'variables'. "
                    f"Các biến hiện có: {available}."
                )
            return float(variables[node.id])

        if isinstance(node, ast.UnaryOp):
            operand = _eval(node.operand)
            if isinstance(node.op, ast.UAdd):
                return +operand
            if isinstance(node.op, ast.USub):
                return -operand
            raise SafeExpressionError(f"Toán tử một ngôi không được hỗ trợ: {type(node.op).__name__}")

        if isinstance(node, ast.BinOp):
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                if right == 0:
                    raise ZeroDivisionError("Lỗi chia cho 0 trong biểu thức.")
                return left / right
            if isinstance(node.op, ast.Mod):
                if right == 0:
                    raise ZeroDivisionError("Lỗi chia lấy dư cho 0 trong biểu thức.")
                return left % right
            if isinstance(node.op, ast.Pow):
                if abs(right) > MAX_EXPONENT:
                    raise SafeExpressionError(
                        f"Số mũ quá lớn ({right}), vượt ngưỡng an toàn ({MAX_EXPONENT})."
                    )
                return float(left**right)
            raise SafeExpressionError(f"Toán tử hai ngôi không được hỗ trợ: {type(node.op).__name__}")

        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNCTIONS:
                func_name = getattr(node.func, "id", type(node.func).__name__)
                allowed = ", ".join(sorted(ALLOWED_FUNCTIONS.keys()))
                raise SafeExpressionError(
                    f"Hàm '{func_name}' không được phép sử dụng. Chỉ cho phép: {allowed}."
                )
            if node.keywords:
                raise SafeExpressionError("Không hỗ trợ truyền keyword arguments vào hàm toán học.")
            args: list[Any] = []
            for arg in node.args:
                if isinstance(arg, (ast.List, ast.Tuple)):
                    args.append([_eval(elt) for elt in arg.elts])
                else:
                    args.append(_eval(arg))
            func = ALLOWED_FUNCTIONS[node.func.id]
            return float(func(*args))

        raise SafeExpressionError(f"Cú pháp không được phép trong biểu thức: {type(node).__name__}")

    result = _eval(tree)
    if math.isnan(result) or math.isinf(result):
        raise SafeExpressionError("Kết quả tính toán vượt quá giới hạn số thực (NaN/Infinity).")
    return result


class CalculateTool(BaseTool):
    """Thực hiện các phép tính số học, tỷ lệ phần trăm, chênh lệch và chỉ số tài chính bằng Python."""

    name = "calculate"
    description = (
        "Thực hiện mọi phép tính số học, tỷ lệ phần trăm, chênh lệch, hoặc công thức tài chính "
        "(vòng quay vốn lưu động, DSCR, hệ số thanh khoản, đòn bẩy, tăng trưởng...). "
        "Tuyệt đối không tự nhẩm số mà phải gọi tool này. "
        "Mỗi lần gọi chỉ tính DUY NHẤT 1 biểu thức toán học thuần túy; cần tính nhiều chỉ tiêu thì gọi nhiều lần. "
        "Gọi sau khi đã tra cứu đủ số liệu gốc; tỷ lệ % thì nhân 100 trong biểu thức. "
        "Ví dụ: formula_name='Tăng trưởng doanh thu 2025/2024', "
        "expression='(dt_2025 - dt_2024) / dt_2024 * 100', "
        "variables={'dt_2025': 1250000000000, 'dt_2024': 1000000000000}, unit='%', period='FY2025'."
    )
    parameters: dict[str, Any] = {
        "type": "object",
        "properties": {
            "formula_name": {
                "type": "string",
                "description": (
                    "Tên chỉ tiêu hoặc phép tính "
                    "(VD: 'Chênh lệch vốn điều lệ', 'Hệ số thanh toán hiện hành 2025')."
                ),
            },
            "expression": {
                "type": "string",
                "description": (
                    "DUY NHẤT 1 biểu thức toán học Python thuần túy sử dụng tên biến trong `variables` "
                    "hoặc số trực tiếp (VD: '(doanh_thu_2025 - doanh_thu_2024) / doanh_thu_2024 * 100'). "
                    "KHÔNG ghép nhiều biểu thức bằng chữ như 'và'/'and'; mọi biến dùng trong biểu thức "
                    "phải có trong `variables`."
                ),
            },
            "variables": {
                "type": "object",
                "additionalProperties": {"type": "number"},
                "description": (
                    "Bản đồ tên_biến -> giá_trị_số (CHỈ chứa số int/float, KHÔNG đặt 'unit' hay 'period' vào đây; "
                    "VD: {'doanh_thu_2025': 1250000000000, 'doanh_thu_2024': 1000000000000})."
                ),
            },
            "unit": {
                "type": "string",
                "description": "Đơn vị của kết quả (tham số cấp ngoài, VD: 'đồng', 'triệu đồng', '%', 'lần').",
            },
            "period": {
                "type": "string",
                "description": "Kỳ báo cáo (tham số cấp ngoài, VD: 'FY2025', 'FY2024').",
            },
        },
        "required": ["formula_name", "expression"],
        "additionalProperties": False,
    }
    read_only = True

    async def run(self, **kwargs: Any) -> ToolResult:
        formula_name = str(kwargs.get("formula_name") or "").strip()
        expression = normalize_vn_numbers(str(kwargs.get("expression") or "").strip())

        if not formula_name:
            return ToolResult(
                content={"error": "Tham số 'formula_name' không được để trống."},
                is_error=True,
            )
        if not expression:
            return ToolResult(
                content={"error": "Tham số 'expression' không được để trống."},
                is_error=True,
            )

        raw_vars = kwargs.get("variables") or {}
        if not isinstance(raw_vars, dict):
            return ToolResult(
                content={"error": "Tham số 'variables' phải là một object (dict) ánh xạ tên biến -> số."},
                is_error=True,
            )

        clean_vars: dict[str, float] = {}
        for k, v in raw_vars.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                try:
                    clean_vars[str(k)] = float(normalize_vn_numbers(v) if isinstance(v, str) else v)
                except (TypeError, ValueError):
                    return ToolResult(
                        content={
                            "error": (
                                f"Giá trị của biến '{k}' không phải là số hợp lệ: {v!r}. "
                                "'variables' chỉ được chứa giá trị số (int/float); "
                                "nếu là 'unit' hoặc 'period' hãy truyền ở tham số cấp ngoài thay vì trong 'variables'."
                            )
                        },
                        is_error=True,
                    )
            else:
                clean_vars[str(k)] = float(v)

        unit = str(kwargs.get("unit") or "").strip() or None
        period = str(kwargs.get("period") or "").strip() or None

        unused = find_unused_variables(expression, clean_vars)
        if unused:
            listed = ", ".join(f"{k}={clean_vars[k]:g}" for k in unused)
            return ToolResult(
                content={
                    "formula_name": formula_name,
                    "expression": expression,
                    "variables": clean_vars,
                    "error": (
                        f"Biểu thức không dùng các biến đã khai báo: {listed} (không có tên biến, cũng không có "
                        "giá trị đó trong biểu thức). Có thể đã chép nhầm số của kỳ/chỉ tiêu khác. Hãy viết lại "
                        "biểu thức bằng TÊN biến (vd 'a / b'), hoặc bỏ các biến không dùng."
                    ),
                },
                is_error=True,
            )

        try:
            raw_result = evaluate_safe_expression(expression, clean_vars)
        except ZeroDivisionError as exc:
            return ToolResult(
                content={
                    "formula_name": formula_name,
                    "expression": expression,
                    "variables": clean_vars,
                    "error": str(exc),
                },
                is_error=True,
            )
        except SafeExpressionError as exc:
            return ToolResult(
                content={
                    "formula_name": formula_name,
                    "expression": expression,
                    "variables": clean_vars,
                    "error": str(exc),
                },
                is_error=True,
            )
        except Exception as exc:
            return ToolResult(
                content={
                    "formula_name": formula_name,
                    "expression": expression,
                    "variables": clean_vars,
                    "error": f"Lỗi khi thực hiện phép tính: {exc}",
                },
                is_error=True,
            )

        rounded_result = round(raw_result, 4)
        calc_payload: dict[str, Any] = {
            "formula_name": formula_name,
            "expression": expression,
            "variables": clean_vars,
            "result": rounded_result,
            "raw_result": raw_result,
            "unit": unit,
            "period": period,
        }

        return ToolResult(
            content=calc_payload,
            sources=[{"calculation": calc_payload}],
            is_error=False,
        )
