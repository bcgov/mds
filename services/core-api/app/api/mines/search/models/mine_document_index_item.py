from app.api.utils.models_mixins import Base
from app.extensions import db
from sqlalchemy.dialects.postgresql import UUID


class MineDocumentIndexItem(Base):
    __tablename__ = "mine_document_index_item"

    mine_guid = db.Column(
        UUID(as_uuid=True),
        db.ForeignKey("mine.mine_guid", ondelete="CASCADE"),
        primary_key=True,
    )
    source_type = db.Column(db.String(64), primary_key=True)
    item_key = db.Column(db.String(512), primary_key=True)
    content_hash = db.Column(db.String(128), nullable=False)
    indexed_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    chunk_count = db.Column(db.Integer, nullable=False, server_default="0")
