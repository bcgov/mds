from app.api.utils.models_mixins import Base
from app.extensions import db
from sqlalchemy.dialects.postgresql import UUID


class MineDocumentIndexSource(Base):
    __tablename__ = "mine_document_index_source"

    mine_guid = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("mine.mine_guid", ondelete="CASCADE"),
        primary_key=True,
    )
    source_type = db.Column(db.String(64), primary_key=True)
    last_indexed = db.Column(db.DateTime, nullable=True)
    records_as_of = db.Column(db.DateTime, nullable=True)
    indexed_count = db.Column(db.Integer, nullable=False, server_default="0")
    last_run_id = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("mine_document_index_run.mine_document_index_run_id", ondelete="SET NULL"),
        nullable=True,
    )
