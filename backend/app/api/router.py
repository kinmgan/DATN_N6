"""Gom router của các module. Thêm module mới -> include ở đây."""

from fastapi import APIRouter

from app.modules.appraisal.controllers.appraisal_admin_controller import router as appraisal_admin_router
from app.modules.audit.controllers.audit_controller import router as audit_router
from app.modules.conversation.controllers.conversation_controller import router as conversation_router
from app.modules.credit.controllers.credit_controller import router as credit_router
from app.modules.external_query.controllers.external_query_controller import router as external_query_router
from app.modules.identity.controllers.auth_controller import router as auth_router
from app.modules.identity.controllers.users_controller import router as users_router
from app.modules.investigation.controllers.investigation_controller import router as investigation_router
from app.modules.knowledge.controllers.knowledge_controller import router as knowledge_router
from app.modules.overview.controllers.overview_admin_controller import router as overview_admin_router
from app.modules.overview.controllers.overview_controller import router as overview_router
from app.modules.workspace.controllers.workspace_controller import router as workspace_router

api_router = APIRouter()
for r in (
    auth_router,
    users_router,
    credit_router,
    workspace_router,
    knowledge_router,
    external_query_router,
    conversation_router,
    audit_router,
    investigation_router,
    overview_admin_router,
    overview_router,
    appraisal_admin_router,
):
    api_router.include_router(r)
