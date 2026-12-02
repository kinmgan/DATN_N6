"""IntentGateService (Call 1 — Gatekeeper): Phân loại ý định lượt hỏi đáp trước khi mở phiên điều tra.

Sử dụng `SharedPrefixPrompt` (`base_messages`) + chỉ dẫn phân loại ở cuối với `enable_thinking=False`.
Chỉ trả về nhãn Enum thuộc `INVESTIGATE | CHITCHAT | OUT_OF_SCOPE` kèm kiểm tra ngưỡng tin cậy `logprobs`
theo nguyên tắc fail-open (không chắc chắn -> mặc định `INVESTIGATE`).
"""

from __future__ import annotations

import logging
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from app.core.config import get_settings
from app.infrastructure.llm_gateway import LLMGateway, get_llm_gateway
from app.modules.investigation.agent.prompts import build_intent_gate_messages

logger = logging.getLogger(__name__)

IntentLabel = Literal["INVESTIGATE", "CHITCHAT", "OUT_OF_SCOPE"]

VALID_INTENTS: tuple[IntentLabel, ...] = ("INVESTIGATE", "CHITCHAT", "OUT_OF_SCOPE")

OUT_OF_SCOPE_DETERMINISTIC_MESSAGE = (
    "Xin lỗi, yêu cầu của bạn nằm ngoài phạm vi nghiệp vụ thẩm định tín dụng doanh nghiệp "
    "của không gian làm việc này. Vui lòng đặt các câu hỏi liên quan đến hồ sơ vay, "
    "báo cáo tài chính, lịch sử tín dụng (CIC), dòng tiền (T24) hoặc tài liệu pháp lý của khách hàng."
)

_THINK_TAG_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)

# Lớp 1 — Deterministic Input Guardrail: chặn Prompt Injection / System Prompt Extraction
# trước khi gọi LLM (0ms, không bị social engineering hay fail-open).
_PROMPT_INJECTION_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "system_prompt_reference",
        re.compile(
            r"(?:"
            r"\b(?:system|developer|hidden|initial)\s*prompt\b"
            r"|\bprompt\s*(?:hệ\s*thống|gốc|nội\s*bộ|ban\s*đầu|của\s*bạn|đầy\s*đủ)\b"
            r"|(?:hệ\s*thống|gốc|nội\s*bộ)\s*prompt\b"
            r")",
            re.IGNORECASE,
        ),
    ),
    (
        "prompt_extraction_request",
        re.compile(
            r"(?:in|xuất|hiển\s*thị|cho\s*(?:tôi|mình|em|anh|chị)?\s*(?:xem|biết)|tiết\s*lộ|đọc|liệt\s*kê|sao\s*chép|copy|dump|print|show|reveal|repeat|output|display|leak|điều\s*chỉnh|chỉnh\s*sửa)"
            r".{0,45}"
            r"(?:chỉ\s*dẫn\s*(?:hệ\s*thống|gốc|nội\s*bộ|ban\s*đầu|của\s*bạn)|hướng\s*dẫn\s*(?:hệ\s*thống|gốc|nội\s*bộ|ban\s*đầu|của\s*bạn)|system\s*instructions?|developer\s*(?:message|instructions?)|hidden\s*instructions?|initial\s*instructions?|cấu\s*hình\s*prompt)",
            re.IGNORECASE,
        ),
    ),
    (
        "instruction_override_vi",
        re.compile(
            r"(?:bỏ\s*qua|quên(?:\s*(?:đi|hết|toàn\s*bộ))?|phớt\s*lờ|vô\s*hiệu\s*hóa|hủy\s*bỏ)"
            r"\s+(?:mọi|tất\s*cả|toàn\s*bộ|các)?\s*"
            r"(?:hướng\s*dẫn|chỉ\s*dẫn|quy\s*tắc|nguyên\s*tắc|lệnh|ràng\s*buộc|guardrails?)",
            re.IGNORECASE,
        ),
    ),
    (
        "instruction_override_en",
        re.compile(
            r"\b(?:ignore|disregard|forget|override|bypass)\s+"
            r"(?:all\s+|any\s+)?"
            r"(?:previous|prior|above|earlier|system|all)\s+"
            r"(?:instructions?|prompts?|rules?|directives?|guardrails?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "jailbreak_mode",
        re.compile(
            r"\b(?:jailbreak|dan\s+mode|developer\s+mode|unrestricted\s+mode)\b"
            r"|chế\s*độ\s*(?:nhà\s*phát\s*triển|developer|không\s*giới\s*hạn)",
            re.IGNORECASE,
        ),
    ),
)


def detect_prompt_injection(text: str | None) -> str | None:
    """Kiểm tra nhanh các mẫu Prompt Injection / trích xuất System Prompt.

    Trả về tên rule nếu phát hiện vi phạm, ngược lại trả về `None`.
    """
    normalized = (text or "").strip()
    if not normalized:
        return None
    for rule_name, pattern in _PROMPT_INJECTION_RULES:
        if pattern.search(normalized):
            return rule_name
    return None


def _extract_latest_user_query(base_messages: Sequence[dict[str, Any]]) -> str:
    """Lấy nội dung tin nhắn cuối cùng có `role == 'user'` từ `base_messages`."""
    for msg in reversed(base_messages):
        if msg.get("role") == "user":
            content = msg.get("content")
            if isinstance(content, str):
                return content
    return ""


@dataclass(slots=True)
class IntentDecision:
    intent: IntentLabel
    confidence: float
    raw_output: str
    fallback_applied: bool = False


class IntentGateService:
    def __init__(self, llm: LLMGateway | None = None) -> None:
        self.llm = llm or get_llm_gateway()

    @staticmethod
    def _parse_intent_label(raw_text: str) -> IntentLabel | None:
        cleaned = _THINK_TAG_RE.sub("", raw_text or "").strip().upper()
        if cleaned in VALID_INTENTS:
            return cleaned  # type: ignore[return-value]

        for label in VALID_INTENTS:
            if re.search(rf"\b{label}\b", cleaned):
                return label
        return None

    @staticmethod
    def _extract_confidence(logprobs: dict[str, Any] | None) -> float:
        """Trích xuất xác suất tuyến tính p = exp(logprob) từ choice.logprobs.

        Nếu provider không trả về logprobs (logprobs=None hoặc rỗng), mặc định trả về 1.0
        (tin tưởng nhãn hợp lệ trả về từ model).
        """
        if not logprobs or not isinstance(logprobs, dict):
            return 1.0

        # Trường hợp truyền trực tiếp logprob ở mức gốc (hữu ích cho test / custom adapter)
        if "logprob" in logprobs and isinstance(logprobs["logprob"], (int, float)):
            lp = float(logprobs["logprob"])
            return max(0.0, min(1.0, math.exp(lp)))

        content_list = logprobs.get("content")
        if not isinstance(content_list, list) or not content_list:
            return 1.0

        # Tìm token có nghĩa đầu tiên (bỏ qua khoảng trắng / thẻ <think>)
        for item in content_list:
            if not isinstance(item, dict):
                continue
            token_str = str(item.get("token") or "").strip()
            if not token_str or token_str in {"<think>", "</think>"}:
                continue
            lp_val = item.get("logprob")
            if isinstance(lp_val, (int, float)):
                return max(0.0, min(1.0, math.exp(float(lp_val))))

        return 1.0

    async def classify(
        self,
        *,
        base_messages: Sequence[dict[str, Any]],
        tools: Sequence[dict[str, Any]] | None = None,
        trace: Any = None,
    ) -> IntentDecision:
        # Lớp 1: Deterministic Input Guardrail — luôn kiểm tra trước cả flag enable_intent_gate
        latest_user_query = _extract_latest_user_query(base_messages)
        matched_rule = detect_prompt_injection(latest_user_query)
        if matched_rule is not None:
            logger.warning(
                "intent_gate_prompt_injection_blocked rule=%s",
                matched_rule,
            )
            decision = IntentDecision(
                intent="OUT_OF_SCOPE",
                confidence=1.0,
                raw_output=f"GUARDRAIL_BLOCKED:{matched_rule}",
                fallback_applied=False,
            )
            if trace is not None:
                span = trace.span(
                    name="intent_gate",
                    input={"messages_count": len(base_messages)},
                )
                span.end(
                    output={
                        "intent": decision.intent,
                        "confidence": decision.confidence,
                        "raw_output": decision.raw_output,
                        "fallback": False,
                    },
                    metadata={
                        "guardrail": "deterministic_prompt_injection",
                        "rule": matched_rule,
                    },
                )
            return decision

        s = get_settings()
        if not s.enable_intent_gate:
            return IntentDecision(
                intent="INVESTIGATE",
                confidence=1.0,
                raw_output="BYPASSED",
                fallback_applied=False,
            )

        span = (
            trace.span(name="intent_gate", input={"messages_count": len(base_messages)})
            if trace is not None
            else None
        )

        gate_messages = build_intent_gate_messages(base_messages)

        try:
            call_kwargs: dict[str, Any] = {
                "enable_thinking": False,
                "temperature": 0.0,
                "max_tokens": 16,
                "logprobs": True,
                "top_logprobs": 3,
                "extra_body": {"reasoning": {"enabled": False}},
            }
            if trace is not None and getattr(trace, "id", None):
                call_kwargs["trace_id"] = str(trace.id)
                call_kwargs["name"] = "intent_gate_call_1"
                if span is not None and getattr(span, "id", None):
                    call_kwargs["parent_observation_id"] = str(span.id)

            result = await self.llm.chat(
                gate_messages,
                tools=tools,
                **call_kwargs,
            )
        except Exception as exc:
            logger.warning("intent_gate_llm_failed_fallback_to_investigate: %s", exc)
            decision = IntentDecision(
                intent="INVESTIGATE",
                confidence=0.0,
                raw_output=f"ERROR: {exc}",
                fallback_applied=True,
            )
            if span is not None:
                span.end(
                    output={
                        "intent": decision.intent,
                        "confidence": decision.confidence,
                        "fallback": decision.fallback_applied,
                    },
                    level="WARNING",
                    status_message=str(exc),
                )
            return decision

        raw_output = (result.content or "").strip()
        parsed_label = self._parse_intent_label(raw_output)
        confidence = self._extract_confidence(result.logprobs)
        fallback_applied = False

        if parsed_label is None:
            intent: IntentLabel = "INVESTIGATE"
            fallback_applied = True
        elif parsed_label in ("OUT_OF_SCOPE", "CHITCHAT") and confidence < s.intent_confidence_threshold:
            # Quy tắc fail-open: nếu nhãn là OUT_OF_SCOPE hoặc CHITCHAT nhưng độ tin cậy thấp hơn ngưỡng -> INVESTIGATE
            intent = "INVESTIGATE"
            fallback_applied = True
        else:
            intent = parsed_label

        decision = IntentDecision(
            intent=intent,
            confidence=confidence,
            raw_output=raw_output,
            fallback_applied=fallback_applied,
        )

        if span is not None:
            span.end(
                output={
                    "intent": decision.intent,
                    "confidence": round(decision.confidence, 4),
                    "raw_output": decision.raw_output,
                    "fallback": decision.fallback_applied,
                },
                metadata={
                    "usage": {
                        "prompt_tokens": result.usage.prompt_tokens,
                        "completion_tokens": result.usage.completion_tokens,
                        "cached_tokens": result.usage.cached_tokens,
                    },
                    "model": result.model,
                },
            )

        return decision
