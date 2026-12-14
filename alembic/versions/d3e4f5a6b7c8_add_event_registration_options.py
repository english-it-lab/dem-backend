"""add event registration faculty and course options

Revision ID: d3e4f5a6b7c8
Revises: c9d8e7f6a5b4
Create Date: 2026-12-07 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d3e4f5a6b7c8"
down_revision: str | Sequence[str] | None = "c9d8e7f6a5b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("event_applications", sa.Column("faculty_id", sa.Integer(), nullable=False))
    op.add_column("event_applications", sa.Column("course_id", sa.Integer(), nullable=False))
    op.create_foreign_key(
        "fk_event_applications_faculty_id_faculties",
        "event_applications",
        "faculties",
        ["faculty_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_event_applications_course_id_courses",
        "event_applications",
        "courses",
        ["course_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_table(
        "event_registration_faculties",
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("events.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("faculty_id", sa.Integer(), sa.ForeignKey("faculties.id", ondelete="CASCADE"), primary_key=True),
    )
    op.create_table(
        "event_registration_courses",
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("events.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("course_id", sa.Integer(), sa.ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table("event_registration_courses")
    op.drop_table("event_registration_faculties")
    op.drop_constraint("fk_event_applications_course_id_courses", "event_applications", type_="foreignkey")
    op.drop_constraint("fk_event_applications_faculty_id_faculties", "event_applications", type_="foreignkey")
    op.drop_column("event_applications", "course_id")
    op.drop_column("event_applications", "faculty_id")
