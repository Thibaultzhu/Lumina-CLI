from alembic import op
from app.core import env, mock

revision = "004"
down_revision = "003"


def upgrade():
    op.execute("""
    create table write_gate (singleton boolean primary key default true check(singleton),
        enabled boolean not null, epoch bigint not null default 1, changed_at timestamptz default now());
    alter table users add column enabled boolean not null default true,
        add column generate boolean not null default true,
        add column playground boolean not null default true,
        add column api boolean not null default true,
        add column allowed_models text[], add column daily numeric, add column monthly numeric,
        add column concurrency int not null default 8, add column policy_version bigint not null default 1;
    alter table api_keys add column owner_id text references users, add column enabled boolean not null default true,
        add column policy_version bigint not null default 1;
    update api_keys k set owner_id=coalesce((select owner_id from connections where tenant_id=k.tenant_id),
        (select id from users where tenant_id=k.tenant_id and role='admin' order by username!='admin',id limit 1));
    alter table generation_tasks add column user_id text references users, add column gate_epoch bigint not null default 0;
    update generation_tasks g set user_id=coalesce((select owner_id from api_keys where id=g.api_key_id),
        (select owner_id from connections where tenant_id=g.tenant_id),
        (select id from users where tenant_id=g.tenant_id order by username!='admin',id limit 1));
    create index tasks_user_time on generation_tasks(user_id,created_at);
    alter table usage_records add column reserved numeric not null default 0;
    update usage_records set reserved=coalesce(actual,estimate,0);
    """)
    op.execute(
        "insert into write_gate(enabled) values ("
        + ("true" if mock or env.get("LIVE_WRITES") == "1" else "false")
        + ")"
    )


def downgrade():
    op.execute("""alter table usage_records drop column reserved;
    alter table generation_tasks drop column user_id,drop column gate_epoch;
    alter table api_keys drop column owner_id,drop column enabled,drop column policy_version;
    alter table users drop column enabled,drop column generate,drop column playground,drop column api,
    drop column allowed_models,drop column daily,drop column monthly,drop column concurrency,drop column policy_version;
    drop table write_gate;""")
