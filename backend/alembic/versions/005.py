from alembic import op

revision = "005"
down_revision = "004"


def upgrade():
    op.execute("""
    create table deployment(singleton boolean primary key default true check(singleton),
        api_url text, sync_seconds integer check(sync_seconds between 60 and 604800),
        version bigint not null default 1, created_at timestamptz not null default now());
    insert into deployment default values;
    create table sync_clock(scope text primary key, attempted timestamptz not null,
        succeeded timestamptz, failure text);
    insert into sync_clock select 'user:'||tenant_id,refreshed_at,refreshed_at,null from connections
        where account is not null and refreshed_at is not null;
    insert into sync_clock select 'catalog',now(),max(synced_at),null from models where listed;
    """)


def downgrade():
    op.execute("drop table sync_clock, deployment")
