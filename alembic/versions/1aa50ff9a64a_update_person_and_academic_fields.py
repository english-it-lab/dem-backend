"""update person and academic fields

Revision ID: 1aa50ff9a64a
Revises: c9d8e7f6a5b4
Create Date: 2026-12-12 22:12:48.868735

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1aa50ff9a64a"
down_revision: str | Sequence[str] | None = "c9d8e7f6a5b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("departments", sa.Column("university_id", sa.Integer(), nullable=True))
    op.execute("""
        UPDATE departments AS d
        SET university_id = (
            SELECT DISTINCT t.university_id
            FROM teachers AS t
            WHERE t.department_id = d.id AND t.university_id IS NOT NULL
        )
    """)
    op.alter_column("departments", "university_id", existing_type=sa.Integer(), nullable=False)
    op.create_unique_constraint("uq_departments_university_id_name", "departments", ["university_id", "name"])
    op.create_foreign_key(
        "fk_departments_university_id",
        "departments",
        "universities",
        ["university_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint("uq_faculties_university_id_name", "faculties", ["university_id", "name"])
    op.add_column("participants", sa.Column("study_group", sa.String(length=50), nullable=True))
    op.add_column("people", sa.Column("phone", sa.String(length=15), nullable=True))
    op.execute("""
        UPDATE people AS p
        SET phone = (
            SELECT DISTINCT o.contact_number
            FROM organizers AS o
            WHERE o.person_id = p.id AND o.contact_number IS NOT NULL
        )
    """)
    op.drop_column("organizers", "contact_number")


def downgrade() -> None:
    """Downgrade schema."""
    op.add_column("organizers", sa.Column("contact_number", sa.String(length=15), nullable=True))
    op.execute("""
        UPDATE organizers AS o
        SET contact_number = p.phone
        FROM people AS p
        WHERE p.id = o.person_id
    """)
    op.drop_column("people", "phone")
    op.drop_column("participants", "study_group")
    op.drop_constraint("uq_faculties_university_id_name", "faculties", type_="unique")
    op.drop_constraint("fk_departments_university_id", "departments", type_="foreignkey")
    op.drop_constraint("uq_departments_university_id_name", "departments", type_="unique")
    op.drop_column("departments", "university_id")
