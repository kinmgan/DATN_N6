"""Import toàn bộ model để `Base.metadata` đầy đủ (Alembic, test, script).

Thêm model mới -> import ở đây (hoặc ở `models/__init__.py` của module đó).
"""

from app.infrastructure.database import Base  # noqa: F401
from app.modules.appraisal import models as _appraisal  # noqa: F401
from app.modules.conversation import models as _conversation  # noqa: F401
from app.modules.credit import models as _credit  # noqa: F401
from app.modules.external_query import models as _external_query  # noqa: F401
from app.modules.identity import models as _identity  # noqa: F401
from app.modules.investigation import models as _investigation  # noqa: F401
from app.modules.knowledge import models as _knowledge  # noqa: F401
from app.modules.overview import models as _overview  # noqa: F401
from app.modules.workspace import models as _workspace  # noqa: F401

metadata = Base.metadata
