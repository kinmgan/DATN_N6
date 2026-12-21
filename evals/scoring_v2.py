"""Scorer v2.0 building blocks (G4.2 numeric facts, G4.3 finding key numbers, G4.6 latency / cost).

Everything here is deterministic and LLM-free.

Numeric matching follows the *displayed precision* of the number in the answer:

* "tỷ đồng" with ``d`` decimals  -> tolerance +/- 0.5 * 10^-d tỷ   (2 decimals = +/- 0,005 tỷ)
* "triệu đồng" / "nghìn đồng"     -> same rule in that unit
* full VND (``đồng``, or a bare number >= 1e6) -> exact (+/- 0.5 đồng); the old 0.5 % relative tolerance is gone
* percent -> +/- max(0,01 điểm %, 0.5 * 10^-d)
* ratio / count / days -> half a unit of the displayed last digit (counts and days: exact)

Entity binding: a number only counts for a fact when it sits within +/- ``anchor_window_words`` words
of one *entity anchor* (an anchor containing at least one letter). Purely numeric / date anchors
("2025", "70%", "1.632,71") are period / self-reference hints and are NOT used as the gate, because a
period label usually sits far from the number (table header) and a self-referencing anchor is vacuous.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from evals.schemas import GenerationUsageTrace, GoldFact, NumericSpec, SSEEventRecord

_UNIT_RE = (
    r"(?:\s*(tỷ\s*đồng|tỉ\s*đồng|tỷ|tỉ|triệu\s*đồng|triệu|nghìn\s*đồng|ngàn\s*đồng|nghìn|ngàn|%|lần|ngày|đồng|vnd))?"
)
_MENTION_RE = re.compile(
    r"(?<![A-Za-z0-9_])(-?\d+(?:[.,]\d+)*)" + _UNIT_RE + r"(?![A-Za-z0-9_])",
    re.IGNORECASE,
)
_CITATION_RE = re.compile(
    r"\[\d+\]"
    r"|\[[^\[\]\n]{0,200}?(?:Trang|trang|Page|page|tr\.|Hệ thống|CIC|T24|Điều|Thông tư|Luật|Nghị quyết)[^\[\]\n]{0,200}\]"
)
_LETTER_RE = re.compile(r"[^\W\d_]", re.UNICODE)


# Common abbreviations / synonyms, expanded in BOTH the answer and the anchors before matching so that
# "Nợ/VCSH" satisfies an anchor written "vốn chủ sở hữu". Deliberately short: every entry is a pure synonym.
_ALIASES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(p, re.IGNORECASE | re.UNICODE), r)
    for p, r in (
        (r"(?<!\w)vlđ(?!\w)", "vốn lưu động"),
        (r"(?<!\w)vcsh(?!\w)", "vốn chủ sở hữu"),
        (r"(?<!\w)vđl(?!\w)", "vốn điều lệ"),
        (r"(?<!\w)lnst(?!\w)", "lợi nhuận sau thuế"),
        (r"(?<!\w)tsnh(?!\w)", "tài sản ngắn hạn"),
        (r"(?<!\w)tctd(?!\w)", "tổ chức tín dụng"),
        (r"(?<!\w)dt\s+thuần", "doanh thu thuần"),
        (r"(?<!\w)current\s+ratio(?!\w)", "hệ số thanh toán ngắn hạn"),
    )
]


# Scorer 2.1 only: extra synonyms seen in real answers ("Tổng cộng tài sản" is the balance-sheet line name).
# Kept apart from `_ALIASES` so that scorer 2.0 re-scores old runs byte-for-byte as before.
_ALIASES_V21: list[tuple[re.Pattern[str], str]] = [
    (re.compile(p, re.IGNORECASE | re.UNICODE), r)
    for p, r in ((r"tổng\s+cộng\s+tài\s+sản", "tổng tài sản"),)
]

# Hyphen / dash variants. Scorer 2.1 folds them to a space (one char for one char, so offsets are kept):
# documents write "16/NQ HĐQT" or "16/NQ-HĐQT" for the same resolution number.
_DASH_RE = re.compile(r"[-‐‑‒–—]")


def fold_dashes(text: str) -> str:
    """Replace every hyphen / dash with a space, keeping the string length."""
    return _DASH_RE.sub(" ", text or "")


def _ws(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def canon_text(text: str, extended: bool = False) -> str:
    """Expand abbreviations (see `_ALIASES`; `extended` adds scorer-2.1 `_ALIASES_V21`). Idempotent."""
    out = text or ""
    for pat, rep in _ALIASES:
        out = pat.sub(rep, out)
    if extended:
        for pat, rep in _ALIASES_V21:
            out = pat.sub(rep, out)
    return out


@dataclass(frozen=True)
class NumberMention:
    value: float  # as written (not scaled)
    decimals: int  # digits shown after the decimal separator
    unit: str  # ty | trieu | nghin | pct | dong | lan | ngay | raw
    pos: int  # char offset in the (citation-blanked) text
    raw: str


def parse_vn_number(raw: str) -> tuple[float, int] | None:
    """Parse '1.632,71' / '3.631.039.418.696' / '62.86' -> (value, displayed decimals)."""
    s = raw.strip()
    if not s:
        return None
    decimals = 0
    if "." in s and "," in s:
        if s.rfind(",") > s.rfind("."):
            decimals = len(s.split(",")[-1])
            s = s.replace(".", "").replace(",", ".")
        else:
            decimals = len(s.split(".")[-1])
            s = s.replace(",", "")
    elif "." in s:
        parts = s.split(".")
        if len(parts) > 2 or (len(parts) == 2 and len(parts[1]) == 3 and len(parts[0].lstrip("-")) <= 3):
            s = s.replace(".", "")
        else:
            decimals = len(parts[1])
    elif "," in s:
        parts = s.split(",")
        if len(parts) > 2:
            s = s.replace(",", "")
        else:
            decimals = len(parts[1])
            s = s.replace(",", ".")
    try:
        return float(s), decimals
    except ValueError:
        return None


def extract_mentions(text: str) -> list[NumberMention]:
    """Every number in `text` with its displayed precision and unit; citation markers are blanked out."""
    src = _CITATION_RE.sub(lambda m: " " * len(m.group(0)), text or "")
    out: list[NumberMention] = []
    for m in _MENTION_RE.finditer(src):
        parsed = parse_vn_number(m.group(1))
        if parsed is None:
            continue
        val, dec = parsed
        u = (m.group(2) or "").strip().lower()
        if u.startswith(("tỷ", "tỉ")):
            unit = "ty"
        elif u.startswith("triệu"):
            unit = "trieu"
        elif u.startswith(("nghìn", "ngàn")):
            unit = "nghin"
        elif u == "%":
            unit = "pct"
        elif u in ("đồng", "vnd"):
            unit = "dong"
        elif u == "lần":
            unit = "lan"
        elif u == "ngày":
            unit = "ngay"
        else:
            unit = "raw"
        out.append(NumberMention(val, dec, unit, m.start(), m.group(1)))
    return out


_SCALE = {"ty": 1e9, "trieu": 1e6, "nghin": 1e3}


def _within(cand: float, target: float, tol: float) -> bool:
    return abs(cand - target) <= tol * (1 + 1e-12) + 1e-6 + 1e-13 * abs(target)


def mention_matches_value(spec: NumericSpec, m: NumberMention) -> bool:
    """Does this single mention express `spec.value` at its own displayed precision?"""
    g = float(spec.value)
    half_ulp = 0.5 * 10 ** (-m.decimals)
    if spec.unit == "VND":
        if m.unit in _SCALE:
            return _within(m.value * _SCALE[m.unit], g, half_ulp * _SCALE[m.unit])
        if m.unit == "dong" or (m.unit == "raw" and abs(m.value) >= 1e6 and m.decimals == 0):
            return _within(m.value, g, 0.5)
        if m.unit == "raw" and m.decimals >= 2 and abs(g) >= 1e7:
            # bare "1.632,71" under a "(tỷ đồng)" table header
            return _within(m.value * 1e9, g, half_ulp * 1e9)
        return False
    if spec.unit == "%":
        tol = max(0.01, half_ulp)
        if m.unit in ("pct", "raw") and _within(m.value, g, tol):
            return True
        if m.unit == "raw" and m.decimals >= 3 and abs(m.value) <= 5:  # a ratio written as 0,6286
            return _within(m.value * 100.0, g, max(0.01, half_ulp * 100.0))
        return False
    if spec.unit == "ratio":
        if m.unit in ("lan", "raw") and _within(m.value, g, half_ulp):
            return True
        if m.unit == "pct" and _within(m.value / 100.0, g, 0.5 * 10 ** (-(m.decimals + 2))):
            return True
        return False
    if spec.unit == "days":
        return m.unit in ("ngay", "raw") and _within(m.value, g, 0.0)
    # count
    if m.unit in _SCALE:
        return False
    return m.unit in ("raw", "dong", "lan", "ngay") and _within(m.value, g, 0.0 if m.decimals == 0 else half_ulp)


def entity_anchors(spec: NumericSpec) -> list[str]:
    """Anchors that name an entity (contain a letter). Falls back to legacy `anchors_any`."""
    pool = list(spec.anchors) if spec.anchors else list(spec.anchors_any)
    return [a for a in pool if a and _LETTER_RE.search(a)]


def _word_gap(text: str, a: int, b: int) -> int:
    lo, hi = (a, b) if a <= b else (b, a)
    return len(re.findall(r"\s+", text[lo:hi]))


def _anchor_spans(text_low: str, anchors: list[str], extended: bool = False) -> list[tuple[int, int]]:
    """Find anchor phrases in `text_low`.

    2.0: exact substring of the single-spaced anchor. 2.1 (`extended`, `text_low` already dash-folded):
    dashes in the anchor are folded too and any run of whitespace may separate its words.
    """
    spans: list[tuple[int, int]] = []
    for a in anchors:
        al = re.sub(r"\s+", " ", canon_text(a, extended).lower()).strip()
        if extended:
            al = _ws(fold_dashes(al))
        if not al:
            continue
        if extended:
            pat = re.compile(r"\s+".join(re.escape(w) for w in al.split(" ")))
            spans.extend((m.start(), m.end()) for m in pat.finditer(text_low))
            continue
        start = 0
        while (i := text_low.find(al, start)) >= 0:
            spans.append((i, i + len(al)))
            start = i + 1
    return spans


def match_numeric_fact(
    spec: NumericSpec,
    text: str,
    mentions: list[NumberMention] | None = None,
    extended: bool = False,
) -> tuple[bool, bool]:
    """Scorer v2 numeric fact -> `(matched, value_present_but_not_anchored)`.

    `matched` needs a mention that equals the value at its displayed precision AND (when the spec has
    entity anchors) lies within `anchor_window_words` words of one anchor. `extended` = scorer 2.1
    (extra aliases, dash-insensitive anchors); numbers are still read from the unfolded text.
    """
    text = canon_text(text, extended)
    ments = mentions if mentions is not None else extract_mentions(text)
    candidates = [m for m in ments if mention_matches_value(spec, m)]
    if not candidates:
        return False, False
    anchors = entity_anchors(spec)
    if not anchors:
        return True, False
    low = (text or "").lower()
    if extended:
        low = fold_dashes(low)  # same length: mention offsets stay valid
    spans = _anchor_spans(low, anchors, extended)
    if not spans:
        return False, True
    win = spec.anchor_window_words
    for m in candidates:
        for s, e in spans:
            # distance measured from the number to the nearest edge of the anchor phrase
            edge = s if m.pos < s else e
            if _word_gap(low, m.pos, edge) <= win or s <= m.pos <= e:
                return True, False
    return False, True


def keyword_norm(text: str, extended: bool = False) -> str:
    """Lowercase; scorer 2.1 also folds dashes and collapses whitespace (apply to answer AND keywords)."""
    low = (text or "").lower()
    return _ws(fold_dashes(low)) if extended else low


def keyword_fact_ok(gf: GoldFact, answer_low: str, extended: bool = False) -> bool:
    """`answer_low` must come from `keyword_norm(answer, extended)`."""
    any_ok = (not gf.keywords_any) or any(keyword_norm(k, extended) in answer_low for k in gf.keywords_any)
    all_ok = all(keyword_norm(k, extended) in answer_low for k in gf.keywords_all)
    return any_ok and all_ok


def score_facts_v2(facts: list[GoldFact], answer: str, extended: bool = False) -> dict[str, Any]:
    """Weighted fact score (required fact = 2x; any missing required fact caps the score below 0.5).

    A fact passes when its numeric condition (anchored, precision-aware) AND its keyword conditions hold.
    Facts with neither are not scorable by code and are skipped (the judge covers them).
    `extended=True` is scorer 2.1: extra aliases and dash/whitespace-insensitive anchors and keywords.
    """
    answer = canon_text(answer, extended)
    mentions = extract_mentions(answer)
    low = keyword_norm(answer, extended)
    matches: dict[str, bool] = {}
    misses: list[str] = []
    num_total = num_ok = 0
    total_w = got_w = 0
    required_all = True
    for gf in facts:
        has_num = gf.numeric is not None
        has_kw = bool(gf.keywords_any or gf.keywords_all)
        if not has_num and not has_kw:
            continue
        ok = True
        if has_num:
            n_ok = unanchored = False
            for value in (gf.numeric.value, *gf.numeric.alt_values):  # type: ignore[union-attr]
                spec = gf.numeric.model_copy(update={"value": value})  # type: ignore[union-attr]
                hit, loose = match_numeric_fact(spec, answer, mentions, extended)
                n_ok, unanchored = n_ok or hit, unanchored or loose
            unanchored = unanchored and not n_ok
            num_total += 1
            num_ok += 1 if n_ok else 0
            if unanchored:
                misses.append(gf.id)
            ok = n_ok
        if ok and has_kw:
            ok = keyword_fact_ok(gf, low, extended)
        matches[gf.id] = ok
        total_w += gf.weight
        got_w += gf.weight if ok else 0
        if gf.required and not ok:
            required_all = False
    score: float | None = None
    if total_w:
        score = got_w / total_w
        if not required_all:
            score = min(score, 0.49)
        score = round(score, 4)
    return {
        "fact_score": score,
        "fact_required_all": required_all if total_w else None,
        "fact_matches": matches,
        "fact_anchor_misses": misses,
        "num_total": num_total,
        "num_matched": num_ok,
    }


# ---------------------------------------------------------------------------
# G4.3 — finding key numbers (code side of J8)
# ---------------------------------------------------------------------------


def _calc_output_values(tool_calls: list[Any]) -> list[float]:
    vals: list[float] = []
    for tc in tool_calls:
        if tc.tool_name != "calculate" or tc.is_error:
            continue
        for m in re.finditer(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", (tc.output_text or "").replace(",", "")):
            try:
                vals.append(float(m.group(0)))
            except ValueError:
                pass
    return vals


def _calc_value_matches(spec: NumericSpec, vals: list[float]) -> bool:
    g = float(spec.value)
    for v in vals:
        if spec.unit == "VND" and _within(v, g, 1.0):
            return True
        if spec.unit == "%" and (_within(v, g, 0.01) or _within(v * 100.0, g, 0.01)):
            return True
        if spec.unit in ("ratio", "days", "count") and _within(v, g, max(1e-3 * abs(g), 1e-6)):
            return True
    return False


def score_finding_key_numbers(findings: list[Any], answer: str, tool_calls: list[Any]) -> dict[str, dict[str, int]]:
    """For each expected finding: how many `key_numbers` appear in the answer or via a `calculate` output."""
    answer = canon_text(answer)
    mentions = extract_mentions(answer)
    calc_vals = _calc_output_values(tool_calls)
    out: dict[str, dict[str, int]] = {}
    for f in findings:
        if not f.key_numbers:
            continue
        found = via_calc = 0
        for spec in f.key_numbers:
            in_ans, _ = match_numeric_fact(spec, answer, mentions)
            if in_ans:
                found += 1
            elif _calc_value_matches(spec, calc_vals):
                found += 1
                via_calc += 1
        out[f.id] = {"found": found, "total": len(f.key_numbers), "via_calc": via_calc}
    return out


# ---------------------------------------------------------------------------
# G4.6 — latency breakdown from SSE events, cost
# ---------------------------------------------------------------------------


def latency_breakdown(events: list[SSEEventRecord], total_ms: float | None) -> dict[str, Any]:
    """Split wall-clock time by step using the SSE timeline.

    Event semantics (backend): `intent_decided` ends the gate; a `step` event with phase `thinking_step_N`
    starts an LLM turn that lasts until the next event; a `step` with phase `tool_execution` starts a tool
    call that lasts until the next event; the last LLM turn ends at the `token` event; the `token`->`final`
    gap is the stream tail.
    """
    evs = sorted(events, key=lambda e: e.received_ms)
    if not evs:
        return {"gate_ms": None, "llm_ms": None, "tool_ms": None, "final_ms": None, "steps": []}
    gate_end = next((e.received_ms for e in evs if e.event_type == "intent_decided"), None)
    gate_ms = round(gate_end - evs[0].received_ms, 2) if gate_end is not None else None
    steps: list[dict[str, Any]] = []
    llm = tool = 0.0
    for i, e in enumerate(evs):
        if e.event_type != "step":
            continue
        nxt = evs[i + 1].received_ms if i + 1 < len(evs) else (total_ms if total_ms is not None else e.received_ms)
        dur = max(0.0, nxt - e.received_ms)
        phase = str(e.payload.get("phase") or "")
        if phase == "tool_execution":
            tool += dur
            steps.append({"kind": "tool", "step": e.payload.get("step"), "tool": e.payload.get("tool"), "ms": round(dur, 2)})
        elif phase.startswith("thinking"):
            llm += dur
            steps.append({"kind": "llm", "step": e.payload.get("step"), "ms": round(dur, 2)})
    tok = next((e.received_ms for e in evs if e.event_type == "token"), None)
    fin = next((e.received_ms for e in evs if e.event_type == "final"), None)
    final_ms = round(fin - tok, 2) if tok is not None and fin is not None else None
    return {
        "gate_ms": gate_ms,
        "llm_ms": round(llm, 2),
        "tool_ms": round(tool, 2),
        "final_ms": final_ms,
        "steps": steps,
    }


def sse_first_event_times(events: list[SSEEventRecord]) -> tuple[float | None, float | None]:
    """`(first SSE event, first progress event)` in ms. Progress = first `run_started` / `step` event."""
    if not events:
        return None, None
    evs = sorted(events, key=lambda e: e.received_ms)
    prog = next((e.received_ms for e in evs if e.event_type in ("run_started", "step")), None)
    return evs[0].received_ms, prog


def generation_cost_usd(generations: list[GenerationUsageTrace], pricing: dict[str, Any] | None) -> float | None:
    """USD cost = tokens x per-million-token price recorded in the run manifest (`pricing`).

    `pricing` = {"models": {model: {"prompt_per_mtok", "completion_per_mtok", "cached_prompt_per_mtok"?}}}
    or the flat form of one model. Returns None when no price is known (never guesses).
    """
    if not pricing or not generations:
        return None
    table = pricing.get("models") if isinstance(pricing.get("models"), dict) else None
    total = 0.0
    priced = False
    for g in generations:
        p = (table or {}).get(g.model or "") if table else pricing
        if not p or p.get("prompt_per_mtok") is None or p.get("completion_per_mtok") is None:
            continue
        cached_price = p.get("cached_prompt_per_mtok")
        fresh = g.prompt_tokens - (g.cached_tokens if cached_price is not None else 0)
        total += fresh * float(p["prompt_per_mtok"]) / 1e6
        if cached_price is not None:
            total += g.cached_tokens * float(cached_price) / 1e6
        total += g.completion_tokens * float(p["completion_per_mtok"]) / 1e6
        priced = True
    return round(total, 6) if priced else None


def json_dumps(o: Any) -> str:
    return json.dumps(o, ensure_ascii=False, sort_keys=True)
