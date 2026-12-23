from alembic import op

revision = "003"
down_revision = "002"


def upgrade():
    op.execute("""
    CREATE TABLE connections(
      tenant_id text PRIMARY KEY REFERENCES tenants,
      owner_id text UNIQUE NOT NULL REFERENCES users,
      vault bytea, account text, display_name text, balance text,
      refreshed_at timestamptz, revision text NOT NULL
    );
    CREATE TABLE workspace_models(
      tenant_id text REFERENCES connections ON DELETE CASCADE,
      model_id text, version text, name text NOT NULL,
      PRIMARY KEY(tenant_id,model_id),
      FOREIGN KEY(model_id,version) REFERENCES model_schema_versions
    );
    CREATE VIEW visible_models AS
      SELECT b.tenant_id,m.id,m.name,m.provider_id,m.version,m.synced_at,m.enabled
      FROM provider_credentials b JOIN models m ON m.provider_id=b.provider_id
      WHERE b.enabled AND m.listed AND (b.provider_id='mock' OR b.tenant_id='local')
      AND NOT EXISTS(SELECT 1 FROM connections w WHERE w.tenant_id=b.tenant_id)
      UNION ALL
      SELECT w.tenant_id,m.id,w.name,m.provider_id,w.version,x.refreshed_at,m.enabled
      FROM workspace_models w JOIN connections x USING(tenant_id)
      JOIN models m ON m.id=w.model_id JOIN provider_credentials b ON b.tenant_id=w.tenant_id AND b.provider_id=m.provider_id
      WHERE b.enabled AND x.account IS NOT NULL;
    """)


def downgrade():
    op.execute("DROP VIEW visible_models; DROP TABLE workspace_models,connections")
