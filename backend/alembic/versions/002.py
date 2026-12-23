from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    op.execute("""
    ALTER TABLE models ADD COLUMN listed boolean NOT NULL DEFAULT true;
    ALTER TABLE generation_tasks ADD COLUMN media text NOT NULL DEFAULT 'video',
        ADD COLUMN result_keys text[] NOT NULL DEFAULT '{}';
    ALTER TABLE media_assets ADD COLUMN duration_s double precision;
    """)


def downgrade():
    op.execute("""
    ALTER TABLE media_assets DROP COLUMN duration_s;
    ALTER TABLE generation_tasks DROP COLUMN media, DROP COLUMN result_keys;
    ALTER TABLE models DROP COLUMN listed;
    """)
