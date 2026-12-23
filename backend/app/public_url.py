import re
from ipaddress import ip_address
from urllib.parse import urlsplit


def normalize(value):
    if (
        not value
        or len(value) > 512
        or not re.fullmatch(r"https?://[a-zA-Z0-9.:-]+(?:/[a-zA-Z0-9_~-]+)*/?", value)
    ):
        raise ValueError("Invalid API base")
    u = urlsplit(value)
    host = u.hostname or ""
    if (
        not host
        or len(host) > 253
        or u.netloc.endswith(":")
        or u.port == 0
        or any(
            not re.fullmatch("[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
            for part in host.split(".")
        )
    ):
        raise ValueError("Invalid hostname")
    if re.fullmatch("[0-9.]+", host):
        ip_address(host)
    if u.scheme == "http" and host != "localhost":
        try:
            addr = ip_address(host)
        except ValueError:
            raise ValueError("Public domains require HTTPS") from None
        if not (addr.is_private and not addr.is_unspecified and not addr.is_link_local):
            raise ValueError("Public addresses require HTTPS")
    port = "" if u.port in (None, 443 if u.scheme == "https" else 80) else f":{u.port}"
    return f"{u.scheme}://{host}{port}" + u.path.rstrip("/")
