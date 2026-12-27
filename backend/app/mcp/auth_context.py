from contextvars import ContextVar
from uuid import UUID

current_user_id: ContextVar[UUID | None] = ContextVar("mcp_current_user_id", default=None)

request_user = ContextVar("mcp_request_user", default=None)
