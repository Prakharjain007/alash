"""agent 3 - studio tools: task priority and several assignees per task (owner decision O5)

Revision ID: d6e8f0a2b4c5
Revises: c5d7e9f1a3b4
Create Date: 2026-11-30 09:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d6e8f0a2b4c5"
down_revision: str | None = "c5d7e9f1a3b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tasks",
        sa.Column("priority", sa.String(length=8), nullable=False, server_default="normal"),
    )
    op.create_table(
        "task_assignees",
        sa.Column("task_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("studio_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["task_id"], ["tasks.id"], name=op.f("fk_task_assignees_task_id_tasks"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["memberships.id"],
            name=op.f("fk_task_assignees_membership_id_memberships"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["studio_id"],
            ["studios.id"],
            name=op.f("fk_task_assignees_studio_id_studios"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("task_id", "membership_id", name=op.f("pk_task_assignees")),
    )
    op.create_index(op.f("ix_task_assignees_membership_id"), "task_assignees", ["membership_id"])
    # The single assignee becomes the first row of the link table.
    op.execute(
        "INSERT INTO task_assignees (task_id, membership_id, studio_id) "
        "SELECT id, assignee_membership_id, studio_id FROM tasks WHERE assignee_membership_id IS NOT NULL"
    )
    op.drop_constraint("fk_tasks_assignee_membership_id_memberships", "tasks", type_="foreignkey")
    op.drop_column("tasks", "assignee_membership_id")


def downgrade() -> None:
    op.add_column("tasks", sa.Column("assignee_membership_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_tasks_assignee_membership_id_memberships",
        "tasks",
        "memberships",
        ["assignee_membership_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.execute(
        "UPDATE tasks SET assignee_membership_id = a.membership_id FROM ("
        "SELECT DISTINCT ON (task_id) task_id, membership_id FROM task_assignees ORDER BY task_id"
        ") a WHERE a.task_id = tasks.id"
    )
    op.drop_index(op.f("ix_task_assignees_membership_id"), table_name="task_assignees")
    op.drop_table("task_assignees")
    op.drop_column("tasks", "priority")
