from urllib.parse import urlsplit

from app.core import cipher, db

with db() as c:
    for t in c.execute(
        "select id,status,provider_status,source,retry_count,error_code,extract(epoch from updated_at-created_at) elapsed from generation_tasks where provider_id='lumina'"
    ):
        source = t.pop("source")
        print(t, urlsplit(cipher.decrypt(source).decode()).hostname if source else "")
