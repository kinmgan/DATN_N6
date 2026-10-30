"""Nạp dữ liệu mô phỏng từ thư mục `seed/` (JSON). Dùng chung cho 4 mock client."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import get_settings


@lru_cache
def load_seed(name: str) -> Any:
    """`name` ví dụ 'los/applications.json'. Trả [] nếu chưa có file."""
    path: Path = get_settings().seed_dir / name
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))
