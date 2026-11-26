"""Explicit trusted frontend origins shared by CORS and request admission."""
from urllib.parse import urlsplit

DEFAULT_ORIGINS=('http://127.0.0.1:8080','http://localhost:8080')


def frontend_origins(value):
    if not value.strip():
        return list(DEFAULT_ORIGINS)
    origins=[]
    for item in value.split(','):
        origin=item.strip()
        parsed=urlsplit(origin)
        if (not origin or '*' in origin or any(c.isspace() for c in origin)
                or parsed.scheme not in ('http','https') or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.path or parsed.query or parsed.fragment):
            raise ValueError('MONSOON_CORS_ORIGINS requires explicit HTTP(S) origins without paths or wildcards')
        _=parsed.port  # Reject malformed ports during startup.
        if origin not in origins:
            origins.append(origin)
    return origins
