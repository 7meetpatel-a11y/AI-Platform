"""initial schema"""
import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from app.config import settings

revision = "0001"
down_revision = None

def _ts(): return sa.DateTime(timezone=True)
def _fk(t): return sa.ForeignKey(f"{t}.id", ondelete="CASCADE")

def upgrade():
    pg = op.get_bind().dialect.name == "postgresql"
    if pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table("users", sa.Column("id", sa.Integer, primary_key=True), sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(255), nullable=False), sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("email_verified", sa.Boolean, nullable=False), sa.Column("created_at", _ts(), nullable=False))
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_table("user_settings", sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, _fk("users"), nullable=False, unique=True), sa.Column("theme", sa.String(20), nullable=False),
        sa.Column("preferred_model", sa.String(120)), sa.Column("preferences", sa.JSON, nullable=False))
    op.create_table("conversations", sa.Column("id", sa.Integer, primary_key=True), sa.Column("user_id", sa.Integer, _fk("users"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False), sa.Column("model", sa.String(120), nullable=False),
        sa.Column("created_at", _ts(), nullable=False), sa.Column("updated_at", _ts(), nullable=False))
    op.create_index("ix_conversations_user_id", "conversations", ["user_id"])
    op.create_table("messages", sa.Column("id", sa.Integer, primary_key=True), sa.Column("conversation_id", sa.Integer, _fk("conversations"), nullable=False),
        sa.Column("role", sa.String(20), nullable=False), sa.Column("content", sa.Text, nullable=False), sa.Column("sources", sa.JSON),
        sa.Column("created_at", _ts(), nullable=False))
    op.create_index("ix_messages_conversation_id", "messages", ["conversation_id"])
    op.create_table("documents", sa.Column("id", sa.Integer, primary_key=True), sa.Column("user_id", sa.Integer, _fk("users"), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False), sa.Column("file_type", sa.String(20), nullable=False),
        sa.Column("storage_path", sa.String(500), nullable=False), sa.Column("processing_status", sa.String(20), nullable=False),
        sa.Column("page_count", sa.Integer, nullable=False), sa.Column("word_count", sa.Integer, nullable=False),
        sa.Column("size_bytes", sa.Integer, nullable=False), sa.Column("note", sa.String(500)), sa.Column("created_at", _ts(), nullable=False))
    op.create_index("ix_documents_user_id", "documents", ["user_id"])
    op.create_table("document_chunks", sa.Column("id", sa.Integer, primary_key=True), sa.Column("document_id", sa.Integer, _fk("documents"), nullable=False),
        sa.Column("chunk_text", sa.Text, nullable=False), sa.Column("page_number", sa.Integer, nullable=False),
        sa.Column("embedding", Vector(settings.embedding_dim) if pg else sa.JSON))
    op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"])
    if pg:  # fast approximate nearest-neighbour search for RAG
        op.execute("CREATE INDEX ix_document_chunks_embedding ON document_chunks USING hnsw (embedding vector_cosine_ops)")
    op.create_table("generated_images", sa.Column("id", sa.Integer, primary_key=True), sa.Column("user_id", sa.Integer, _fk("users"), nullable=False),
        sa.Column("prompt", sa.Text, nullable=False), sa.Column("model", sa.String(160), nullable=False), sa.Column("style", sa.String(40)),
        sa.Column("aspect_ratio", sa.String(10), nullable=False), sa.Column("quality", sa.String(10), nullable=False),
        sa.Column("width", sa.Integer, nullable=False), sa.Column("height", sa.Integer, nullable=False),
        sa.Column("image_path", sa.String(500), nullable=False), sa.Column("created_at", _ts(), nullable=False))
    op.create_index("ix_generated_images_user_id", "generated_images", ["user_id"])

def downgrade():
    for t in ["generated_images", "document_chunks", "documents", "messages", "conversations", "user_settings", "users"]:
        op.drop_table(t)
