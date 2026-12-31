"""WSGI service exposed at /postage?total=N."""
from urllib.parse import parse_qs

from rates import postage


def checkout(total):
    return total + postage(total)


def application(environ, start_response):
    try:
        total = int(parse_qs(environ["QUERY_STRING"])["total"][0])
        result = postage(total)
    except (ValueError, KeyError):
        start_response("400 Bad Request", [])
        return [b"invalid"]
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [str(result).encode()]
