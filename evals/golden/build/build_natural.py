"""Sinh `golden_set.natural.json` từ `golden_set.json` + bảng câu hỏi tự nhiên.

Bộ câu hỏi tự nhiên chỉ đổi câu chữ của `question`; gold, evidence, tool kỳ vọng và cách chấm giữ
nguyên theo golden. Sinh từ golden để mỗi lần golden đổi phiên bản, bộ tự nhiên đi theo, không lệch.

    # 1. (một lần) tách bảng câu hỏi từ file tự nhiên đang có
    python -m evals.golden.build.build_natural --extract evals/golden/golden_set.natural.v2.0.0.json
    # 2. sinh bộ tự nhiên từ golden hiện tại
    python -m evals.golden.build.build_natural

    # 3. bộ câu hỏi viết lại kèm sửa đáp án (từng chỗ sửa có lý do trong file overrides)
    python -m evals.golden.build.build_natural --questions evals/golden/golden_set.natural.v3.1.0.qa.json \\
        --overrides evals/golden/build/answer_overrides.v3.1.0.json --out evals/golden/golden_set.natural.v3.1.0.json

Bản golden cũ không bị đụng tới: đầu vào chỉ được đọc, đầu ra mặc định là `golden_set.natural.json`.
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

GOLDEN_DIR = Path(__file__).resolve().parents[1]
QUESTIONS_PATH = Path(__file__).resolve().parent / "natural_questions.json"
GOLDEN_PATH = GOLDEN_DIR / "golden_set.json"
OUT_PATH = GOLDEN_DIR / "golden_set.natural.json"


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def extract(natural_path: Path, out: Path) -> dict[str, str]:
    """Lấy `{id: question}` từ một file golden tự nhiên đã có."""
    table = {q["id"]: q["question"] for q in _load(natural_path)["questions"]}
    out.write_text(json.dumps(table, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return table


def build(golden: dict[str, Any], table: dict[str, str]) -> dict[str, Any]:
    """Bản sao của golden, chỉ thay `question` theo bảng. Mọi câu của golden phải có trong bảng và ngược lại."""
    ids = [q["id"] for q in golden["questions"]]
    missing = sorted(set(ids) - set(table))
    extra = sorted(set(table) - set(ids))
    if missing or extra:
        raise SystemExit(f"Bảng câu hỏi tự nhiên lệch golden: thiếu {missing}, thừa {extra}")
    out = copy.deepcopy(golden)
    for q in out["questions"]:
        q["question"] = table[q["id"]]
    return out


def question_table(data: Any) -> dict[str, str]:
    """Bảng `{id: question}`: nhận cả dạng bảng lẫn file `.qa.json` (danh sách câu hỏi - đáp án)."""
    return {q["id"]: q["question"].strip() for q in data} if isinstance(data, list) else data


def apply_overrides(dataset: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """Sửa đáp án theo file overrides: thay trường cấp câu, sửa/thêm từng `gold_facts` và `gold_evidence` theo id."""
    out = copy.deepcopy(dataset)
    by_id = {q["id"]: q for q in out["questions"]}
    for qid, change in overrides["questions"].items():
        question = by_id[qid]
        question.update(change.get("set", {}))
        for key in ("gold_facts", "gold_evidence"):
            items = {item["id"]: item for item in question[key]}
            for item_id, patch in change.get(key, {}).items():
                if item_id in items:
                    items[item_id].update(patch)
                else:
                    question[key].append({"id": item_id, **patch})
    out["dataset_version"] = overrides["dataset_version"]
    return out


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--extract", metavar="NATURAL_JSON", help="tách bảng câu hỏi từ file tự nhiên này rồi dừng")
    ap.add_argument("--golden", default=str(GOLDEN_PATH))
    ap.add_argument("--questions", default=str(QUESTIONS_PATH))
    ap.add_argument("--overrides", help="file JSON sửa đáp án kèm lý do")
    ap.add_argument("--out", default=str(OUT_PATH))
    args = ap.parse_args(argv)

    if args.extract:
        table = extract(Path(args.extract), Path(args.questions))
        print(f"[OK] {len(table)} câu hỏi tự nhiên -> {args.questions}")
        return 0

    golden = _load(Path(args.golden))
    natural = build(golden, question_table(_load(Path(args.questions))))
    if args.overrides:
        natural = apply_overrides(natural, _load(Path(args.overrides)))
    from evals.schemas import GoldenDataset

    GoldenDataset.model_validate(natural)
    Path(args.out).write_text(json.dumps(natural, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[OK] natural v{natural['dataset_version']}: {len(natural['questions'])} câu -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
