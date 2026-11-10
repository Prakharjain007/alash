"""multiple Google Drives per studio, chosen per booking or function folder

Revision ID: b8e1f0a2c9d4
Revises: a7d2e9c41b30
Create Date: 2026-11-10
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b8e1f0a2c9d4"
down_revision: str | None = "a7d2e9c41b30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("uq_drive_connections_studio_id", "drive_connections", type_="unique")
    op.create_index("ix_drive_connections_studio_id", "drive_connections", ["studio_id"])
    op.add_column(
        "drive_connections", sa.Column("is_default", sa.Boolean(), server_default=sa.text("false"), nullable=False)
    )
    op.execute("UPDATE drive_connections SET is_default = true")

    op.create_table(
        "drive_folders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("studio_id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.String(length=80), nullable=False),
        sa.Column("drive_folder_id", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["studio_id"], ["studios.id"], name=op.f("fk_drive_folders_studio_id_studios"), ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["connection_id"], ["drive_connections.id"], name=op.f("fk_drive_folders_connection_id_drive_connections"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_drive_folders")),
        sa.UniqueConstraint("connection_id", "key", name=op.f("uq_drive_folders_connection_id")),
    )
    op.create_index(op.f("ix_drive_folders_studio_id"), "drive_folders", ["studio_id"])

    for table in ("orders", "photo_folders", "photos"):
        op.add_column(table, sa.Column("drive_connection_id", sa.Uuid(), nullable=True))
        op.create_foreign_key(
            op.f(f"fk_{table}_drive_connection_id_drive_connections"),
            table,
            "drive_connections",
            ["drive_connection_id"],
            ["id"],
            ondelete="SET NULL",
        )

    # Existing single-Drive studios: their folder ids move into drive_folders; photos already in
    # Drive are marked as held by that connection.
    op.execute(
        """
        INSERT INTO drive_folders (id, studio_id, connection_id, key, drive_folder_id)
        SELECT gen_random_uuid(), o.studio_id, c.id, 'order:' || o.id, o.drive_folder_id
        FROM orders o JOIN drive_connections c ON c.studio_id = o.studio_id
        WHERE o.drive_folder_id IS NOT NULL
        """
    )
    op.execute(
        """
        INSERT INTO drive_folders (id, studio_id, connection_id, key, drive_folder_id)
        SELECT gen_random_uuid(), f.studio_id, c.id, 'folder:' || f.id, f.drive_folder_id
        FROM photo_folders f JOIN drive_connections c ON c.studio_id = f.studio_id
        WHERE f.drive_folder_id IS NOT NULL
        """
    )
    op.execute(
        """
        UPDATE photos p SET drive_connection_id = c.id
        FROM drive_connections c
        WHERE c.studio_id = p.studio_id AND p.drive_file_id IS NOT NULL
        """
    )
    op.drop_column("orders", "drive_folder_id")
    op.drop_column("photo_folders", "drive_folder_id")


def downgrade() -> None:
    op.add_column("photo_folders", sa.Column("drive_folder_id", sa.String(length=128), nullable=True))
    op.add_column("orders", sa.Column("drive_folder_id", sa.String(length=128), nullable=True))
    for table in ("photos", "photo_folders", "orders"):
        op.drop_constraint(op.f(f"fk_{table}_drive_connection_id_drive_connections"), table, type_="foreignkey")
        op.drop_column(table, "drive_connection_id")
    op.drop_index(op.f("ix_drive_folders_studio_id"), table_name="drive_folders")
    op.drop_table("drive_folders")
    op.drop_column("drive_connections", "is_default")
    op.drop_index("ix_drive_connections_studio_id", table_name="drive_connections")
    op.create_unique_constraint("uq_drive_connections_studio_id", "drive_connections", ["studio_id"])
