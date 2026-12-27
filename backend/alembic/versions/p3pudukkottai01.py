"""phase 3: Pudukkottai asset provenance, imports, status history, verification

Revision ID: p3pudukkottai01
Revises: 12b8a89ec2ce
Create Date: 2026-12-26
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op


revision: str = "p3pudukkottai01"
down_revision: str | None = "12b8a89ec2ce"
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("is_admin", sa.Boolean(), nullable=False, server_default="0"))

    op.create_table(
        "dataset_sources",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("dataset_name", sa.String(length=180), nullable=True),
        sa.Column("publisher", sa.String(length=180), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("license", sa.String(length=120), nullable=True),
        sa.Column("coverage", sa.String(length=255), nullable=True),
        sa.Column("retrieval_date", sa.Date(), nullable=True),
        sa.Column("is_official", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "dataset_imports",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("source_id", sa.String(length=36), sa.ForeignKey("dataset_sources.id"), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=40), nullable=False),
        sa.Column("uploaded_by", sa.String(length=36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="pending_confirmation"),
        sa.Column("total_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("valid_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("invalid_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duplicate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("imported_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("rejected_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("summary", sa.JSON(), nullable=True),
        sa.Column("snapshot", sa.JSON(), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rolled_back_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_dataset_imports_source_id", "dataset_imports", ["source_id"])

    op.create_table(
        "streetlight_status_history",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("streetlight_id", sa.String(length=36), sa.ForeignKey("streetlights.id"), nullable=False),
        sa.Column("old_status", sa.String(length=40), nullable=True),
        sa.Column("new_status", sa.String(length=40), nullable=True),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("actor_id", sa.String(length=36), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("source", sa.String(length=60), nullable=False, server_default="manual"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_streetlight_status_history_streetlight_id", "streetlight_status_history", ["streetlight_id"])

    op.create_table(
        "asset_verifications",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column("streetlight_id", sa.String(length=36), sa.ForeignKey("streetlights.id"), nullable=False),
        sa.Column("verified_by", sa.String(length=36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False, server_default="asset"),
        sa.Column("status", sa.Enum("pending", "approved", "rejected", name="verificationstatus", native_enum=False, length=20), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("evidence_url", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_asset_verifications_streetlight_id", "asset_verifications", ["streetlight_id"])

    with op.batch_alter_table("streetlights", recreate="always") as batch:
        batch.add_column(sa.Column("official_asset_id", sa.String(length=120), nullable=True))
        batch.add_column(sa.Column("municipality", sa.String(length=120), nullable=True))
        batch.add_column(sa.Column("street_name", sa.String(length=180), nullable=True))
        batch.add_column(sa.Column("asset_type", sa.String(length=60), nullable=True))
        batch.add_column(sa.Column("wattage", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("installation_date", sa.Date(), nullable=True))
        batch.add_column(sa.Column("source_dataset_id", sa.String(length=36), nullable=True))
        batch.add_column(sa.Column("source_record_id", sa.String(length=120), nullable=True))
        batch.add_column(sa.Column("data_quality_status", sa.String(length=40), nullable=False, server_default="unverified"))
        batch.add_column(sa.Column("verification_status", sa.String(length=20), nullable=False, server_default="pending"))
        batch.add_column(sa.Column("last_verified_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("is_demo", sa.Boolean(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("original_attributes", sa.JSON(), nullable=True))
        batch.alter_column("latitude", existing_type=sa.Float(), nullable=True)
        batch.alter_column("longitude", existing_type=sa.Float(), nullable=True)
        batch.alter_column("status", existing_type=sa.String(length=20), type_=sa.String(length=40), existing_nullable=False)
        batch.create_unique_constraint(
            "uq_streetlight_source_record", ["source_dataset_id", "source_record_id"]
        )

    op.create_index("ix_streetlights_official_asset_id", "streetlights", ["official_asset_id"])
    op.create_index("ix_streetlights_source_record_id", "streetlights", ["source_record_id"])
    op.create_index("ix_streetlights_municipality", "streetlights", ["municipality"])
    op.create_index("ix_streetlights_verification_status", "streetlights", ["verification_status"])
    op.create_index("ix_streetlights_source_dataset_id", "streetlights", ["source_dataset_id"])
    op.create_index(
        "ix_streetlights_municipality_ward", "streetlights", ["municipality", "ward"]
    )

    op.execute("UPDATE streetlights SET municipality = 'Coimbatore' WHERE municipality IS NULL")
    op.execute("UPDATE streetlights SET data_quality_status = 'legacy_demonstration' WHERE data_quality_status IS NULL")
    op.execute("UPDATE streetlights SET verification_status = 'pending' WHERE verification_status IS NULL")
    op.execute("UPDATE streetlights SET is_demo = 1 WHERE municipality = 'Coimbatore' AND is_demo = 0")


def downgrade() -> None:
    op.drop_index("ix_streetlights_municipality_ward", table_name="streetlights")
    op.drop_index("ix_streetlights_source_dataset_id", table_name="streetlights")
    op.drop_index("ix_streetlights_verification_status", table_name="streetlights")
    op.drop_index("ix_streetlights_municipality", table_name="streetlights")
    op.drop_index("ix_streetlights_source_record_id", table_name="streetlights")
    op.drop_index("ix_streetlights_official_asset_id", table_name="streetlights")
    with op.batch_alter_table("streetlights", recreate="always") as batch:
        batch.drop_constraint("uq_streetlight_source_record", type_="unique")
        batch.drop_column("is_demo")
        batch.drop_column("last_verified_at")
        batch.drop_column("verification_status")
        batch.drop_column("data_quality_status")
        batch.drop_column("source_record_id")
        batch.drop_column("source_dataset_id")
        batch.drop_column("installation_date")
        batch.drop_column("wattage")
        batch.drop_column("asset_type")
        batch.drop_column("street_name")
        batch.drop_column("municipality")
        batch.drop_column("official_asset_id")
        batch.alter_column("status", existing_type=sa.String(length=40), type_=sa.String(length=20), existing_nullable=False)
        batch.alter_column("longitude", existing_type=sa.Float(), nullable=False)
        batch.alter_column("latitude", existing_type=sa.Float(), nullable=False)

    op.drop_index("ix_asset_verifications_streetlight_id", table_name="asset_verifications")
    op.drop_table("asset_verifications")
    op.drop_index("ix_streetlight_status_history_streetlight_id", table_name="streetlight_status_history")
    op.drop_table("streetlight_status_history")
    op.drop_index("ix_dataset_imports_source_id", table_name="dataset_imports")
    op.drop_table("dataset_imports")
    op.drop_table("dataset_sources")
    op.drop_column("users", "is_admin")