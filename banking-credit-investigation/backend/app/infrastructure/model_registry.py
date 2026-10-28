"""Import toàn bộ model để đăng ký vào Base.metadata (dùng cho alembic và tooling)."""
from app.infrastructure.database import Base
from app.modules.conversation import models as _conversation  # noqa: F401
from app.modules.credit import models as _credit  # noqa: F401
from app.modules.external_query import models as _external_query  # noqa: F401
from app.modules.identity import models as _identity  # noqa: F401
from app.modules.investigation import models as _investigation  # noqa: F401
from app.modules.knowledge import models as _knowledge  # noqa: F401
from app.modules.workspace import models as _workspace  # noqa: F401

metadata = Base.metadata
