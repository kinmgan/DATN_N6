"""TC_LI_009: user không tồn tại phải tốn thời gian bcrypt như user thật (chống timing attack)."""

from __future__ import annotations

import time

import bcrypt

from app.core.security import DUMMY_PASSWORD_HASH, hash_password, verify_password


def test_dummy_hash_is_valid_bcrypt_with_same_cost_as_real_hashes():
    real_cost = int(hash_password("x").split("$")[2])
    dummy_cost = int(DUMMY_PASSWORD_HASH.split("$")[2])
    assert dummy_cost == real_cost
    # Hợp lệ: checkpw không ném ValueError
    assert bcrypt.checkpw(b"khong-khop", DUMMY_PASSWORD_HASH.encode()) is False


def test_verify_against_dummy_takes_bcrypt_time():
    start = time.perf_counter()
    assert verify_password("bat-ky", DUMMY_PASSWORD_HASH) is False
    elapsed_ms = (time.perf_counter() - start) * 1000
    # Hash không hợp lệ cũ trả về ~0.03ms; bcrypt cost 12 thật luôn > 20ms
    assert elapsed_ms > 20
