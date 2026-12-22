from app.api.utils.models_mixins import AuditMixin, Base
from app.extensions import db
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.schema import FetchedValue


class MineDocumentIndexRun(AuditMixin, Base):
    __tablename__ = "mine_document_index_run"

    mine_document_index_run_id = db.Column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=FetchedValue(),
    )
    mine_guid = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("mine.mine_guid", ondelete="CASCADE"),
        nullable=False,
    )
    status = db.Column(db.String(32), nullable=False)
    source_types = db.Column(db.ARRAY(db.String), nullable=False)
    mode = db.Column(db.String(16), nullable=False)
    trigger_type = db.Column(db.String(16), nullable=False)
    document_count = db.Column(db.Integer, nullable=False, server_default="0")
    record_count = db.Column(db.Integer, nullable=False, server_default="0")
    items_processed = db.Column(db.Integer, nullable=False, server_default="0")
    error_count = db.Column(db.Integer, nullable=False, server_default="0")
    error_message = db.Column(db.String, nullable=True)
    document_results = db.Column(JSONB, nullable=True)
    now_application_guid = db.Column(UUID(as_uuid=True), nullable=True)
    last_run_start = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    last_run_end = db.Column(db.DateTime, nullable=True)
    core_status_task_id = db.Column(db.String(255), nullable=True)
    bulk_batch_id = db.Column(UUID(as_uuid=True), nullable=True)

    @classmethod
    def get_latest_for_scope(cls, mine_guid, now_application_guid=None):
        """Latest run for the whole mine (no application) or for a single NoW application."""
        return (
            cls.query.filter_by(mine_guid=mine_guid, now_application_guid=now_application_guid)
            .order_by(cls.create_timestamp.desc())
            .first()
        )

    @classmethod
    def get_latest_by_mine_guid(cls, mine_guid):
        return (
            cls.query.filter_by(mine_guid=mine_guid)
            .order_by(cls.create_timestamp.desc())
            .first()
        )
