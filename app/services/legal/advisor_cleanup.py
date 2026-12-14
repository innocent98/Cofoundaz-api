"""Removing advisor-request threads when their attachment is hard-deleted.

`advisor_requests` rows cascade with their document or file, but `comments` point at a request
softly (`entity_type`/`entity_id`, no FK), so the thread has to be removed explicitly, BEFORE the
delete that cascades. Imports models only, so the Documents services can call it without a cycle.
"""

import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.models.comment import Comment
from app.db.models.legal import AdvisorRequest

ENTITY_TYPE = "advisor_request"


def delete_request_comments(
    db: Session,
    *,
    document_ids: list[uuid.UUID] | None = None,
    file_ids: list[uuid.UUID] | None = None,
) -> None:
    requests = select(AdvisorRequest.id).where(
        or_(
            AdvisorRequest.document_id.in_(document_ids or []),
            AdvisorRequest.file_id.in_(file_ids or []),
        )
    )
    db.query(Comment).filter(
        Comment.entity_type == ENTITY_TYPE, Comment.entity_id.in_(requests)
    ).delete(synchronize_session=False)
