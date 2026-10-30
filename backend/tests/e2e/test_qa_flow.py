"""Luồng hỏi đáp end-to-end (hỏi -> agent -> bằng chứng -> trích dẫn). TODO(ban): viết khi làm xong agent.

Dùng `tests.fakes.FakeLLMGateway` với kịch bản tool_call -> answer để test xác định (không cần vLLM).
"""

import pytest

pytestmark = pytest.mark.e2e


@pytest.mark.skip(reason="chờ cài đặt agent")
async def test_question_gets_cited_answer():
    ...
