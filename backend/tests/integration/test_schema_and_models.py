"""Kiểm tra model khớp 1-1 với DB do schema.sql tạo ra + các ràng buộc then chốt."""


import pytest
import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy.exc import DBAPIError, IntegrityError

from app.core.enums import FeedbackReason, RatingEnum, UserRole
from app.infrastructure.database import Base, get_engine
from app.modules import registry  # noqa: F401
from app.modules.conversation.models import ConversationThread, Feedback, InteractionTurn
from app.modules.credit.models import Company, CreditApplication
from app.modules.external_query.models import ExternalQueryRecord, ExternalSourceSystem
from app.modules.identity.models import User
from app.modules.workspace.models import SourceDocument, Workspace

pytestmark = pytest.mark.integration


async def test_models_match_database(migrated_db):
    """Không còn khác biệt giữa Base.metadata và DB (cột, kiểu, nullable, FK, index, unique)."""

    def diff(conn):
        ctx = MigrationContext.configure(conn, opts={"compare_type": True})
        return compare_metadata(ctx, Base.metadata)

    async with get_engine().connect() as conn:
        assert await conn.run_sync(diff) == []


async def _mk_graph(session):
    user = User(username="u1", email="u1@x.vn", password_hash="h", role=UserRole.ANALYST)
    company = Company(company_name="ACME", tax_code="0100000001")
    session.add_all([user, company])
    await session.flush()
    app_ = CreditApplication(company_id=company.company_id, requested_amount=1000, loan_term_months=12, facility_type="vay món")
    session.add(app_)
    await session.flush()
    ws = Workspace(credit_application_id=app_.application_id, title="WS")
    session.add(ws)
    await session.flush()
    return user, ws


async def test_defaults_and_roundtrip(session):
    user, ws = await _mk_graph(session)
    assert user.created_at is not None and user.is_active is True  # server default được nạp lại
    thread = ConversationThread(workspace_id=ws.workspace_id)
    session.add(thread)
    await session.flush()
    turn = InteractionTurn(thread_id=thread.thread_id, user_id=user.user_id, user_query="?")
    session.add(turn)
    await session.flush()
    fb = Feedback(user_id=user.user_id, turn_id=turn.turn_id, rating=RatingEnum.BAD,
                  reasons=[FeedbackReason.WRONG_CITATION, FeedbackReason.OTHER])
    session.add(fb)
    await session.flush()
    application_id = ws.credit_application_id  # đọc trước expire_all: lazy-load ngoài greenlet sẽ lỗi MissingGreenlet
    session.expire_all()
    got = (await session.execute(sa.select(Feedback))).scalar_one()
    assert got.reasons == [FeedbackReason.WRONG_CITATION, FeedbackReason.OTHER]  # mảng enum đọc/ghi đúng
    assert got.rating is RatingEnum.BAD

    doc = SourceDocument(
        application_id=application_id,
        workspace_id=None,
        content_id=None,
        doc_title="BCTC 2025",
        document_type="báo cáo tài chính",
        source_url="r2://dms-docs/ANV/01_financial_statements/FY2025/ANV_BCTC.pdf",
    )
    session.add(doc)
    await session.flush()
    assert doc.doc_id is not None and doc.workspace_id is None and doc.content_id is None


async def test_check_constraints_enforced(session):
    await _mk_graph(session)
    session.add(CreditApplication(company_id=(await session.scalar(sa.select(Company.company_id))),
                                  requested_amount=-1, loan_term_months=12, facility_type="x"))
    with pytest.raises(IntegrityError):
        await session.flush()


async def test_external_query_exactly_one_actor_and_append_only(session):
    user, ws = await _mk_graph(session)
    sys_ = ExternalSourceSystem(system_name="CIC", system_code="CIC")
    session.add(sys_)
    await session.flush()
    base = dict(workspace_id=ws.workspace_id, external_source_system_id=sys_.external_source_system_id, lookup_key="k")

    session.add(ExternalQueryRecord(**base))  # không user, không run -> vi phạm CHECK
    with pytest.raises(IntegrityError):
        await session.flush()
    await session.rollback()

    user, ws = await _mk_graph(session)
    sys_ = ExternalSourceSystem(system_name="CIC", system_code="CIC2")
    session.add(sys_)
    await session.flush()
    rec = ExternalQueryRecord(workspace_id=ws.workspace_id, external_source_system_id=sys_.external_source_system_id,
                              user_id=user.user_id, lookup_key="k", response_result={"a": 1})
    session.add(rec)
    await session.flush()

    with pytest.raises(DBAPIError, match="append-only|permission denied"):
        await session.execute(sa.update(ExternalQueryRecord).values(lookup_key="hacked"))
    await session.rollback()


async def test_thread_updated_at_trigger(session):
    _, ws = await _mk_graph(session)
    t = ConversationThread(workspace_id=ws.workspace_id)
    session.add(t)
    await session.commit()  # now() = thời điểm bắt đầu transaction -> cần commit để thấy khác biệt
    before = t.updated_at
    await session.execute(sa.update(ConversationThread).where(ConversationThread.thread_id == t.thread_id).values(title="new"))
    await session.commit()
    after = await session.scalar(sa.select(ConversationThread.updated_at).execution_options(populate_existing=True))
    assert after > before
