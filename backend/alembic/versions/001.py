from alembic import op

revision = "001"
down_revision = None


def upgrade():
    op.execute("""
CREATE TABLE tenants(id text primary key, name text not null, rpm int not null default 300, active_limit int not null default 4, retention int not null default 7, enabled boolean default true);
CREATE TABLE users(id text primary key,tenant_id text references tenants not null,username text unique not null,password_hash text not null,role text check(role in ('admin','user')) not null);
CREATE TABLE api_keys(id text primary key,tenant_id text references tenants not null,name text not null,prefix text not null,digest text unique not null,models text[] not null,rpm int not null,expires_at timestamptz not null,revoked boolean default false,last_used timestamptz,requests bigint default 0,created_at timestamptz default now());
CREATE TABLE providers(id text primary key,version text not null,enabled boolean default true);
CREATE TABLE provider_credentials(ref text primary key,provider_id text references providers not null,tenant_id text references tenants not null,enabled boolean default true);
CREATE TABLE models(id text primary key,provider_id text references providers not null,name text not null,upstream_id text not null,version text not null,enabled boolean default true,synced_at timestamptz default now());
CREATE TABLE model_schema_versions(model_id text references models,version text,raw jsonb not null,normalized jsonb not null,created_at timestamptz default now(),primary key(model_id,version));
CREATE TABLE generation_tasks(
id text primary key, tenant_id text references tenants not null,api_key_id text references api_keys,provider_id text references providers not null,credential_ref text references provider_credentials not null,provider_task_id text,model_id text not null,model_schema_version text not null,request_payload jsonb not null, private_input bytea,request_hash text not null,idempotency_key text,request_id text not null,
status text not null,provider_status text,result_object_key text,source bytea,error_code text,error_message text,
created_at timestamptz default now(),updated_at timestamptz default now(),submitted_at timestamptz,completed_at timestamptz,next_poll_at timestamptz default now(),retry_count int default 0,version int default 0,lease timestamptz, polls int default 0,upstream_log_id text,
foreign key(model_id,model_schema_version) references model_schema_versions,unique(tenant_id,idempotency_key),unique(provider_id,provider_task_id));
CREATE INDEX due ON generation_tasks(status,next_poll_at);
CREATE INDEX history ON generation_tasks(tenant_id,created_at desc);
CREATE TABLE task_events(id bigserial primary key,task_id text references generation_tasks not null,status text not null,reason text,created_at timestamptz default now());
CREATE TABLE outbox_events(task_id text primary key references generation_tasks,version int not null,due timestamptz default now(),sent_at timestamptz,attempts int default 0);
CREATE INDEX delivery ON outbox_events(due);
CREATE TABLE media_assets(id text primary key,tenant_id text references tenants not null,object_key text not null,mime text not null,bytes int not null,width int,height int,store_id bytea,credential_ref text references provider_credentials,created_at timestamptz default now(),expired boolean default false);
CREATE TABLE usage_records(task_id text primary key references generation_tasks,tenant_id text references tenants,api_key_id text references api_keys,elapsed float,estimate numeric,actual numeric,created_at timestamptz default now());
CREATE TABLE audit_logs(id bigserial primary key,tenant_id text references tenants not null,actor text,action text,target text,request_id text,created_at timestamptz default now());
CREATE INDEX audit_history ON audit_logs(tenant_id,created_at desc);
""")


def downgrade():
    op.execute(
        "DROP TABLE audit_logs,usage_records,media_assets,outbox_events,task_events,generation_tasks,model_schema_versions,models,provider_credentials,providers,api_keys,users,tenants"
    )
