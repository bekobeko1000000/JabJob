"""Calls to addresses that an employer typed in: public https hosts only.

Without this check our server could be used to look around its own network (databases, storage,
cloud metadata). The address is checked again at the moment of connecting, so a host name that
changes its address in between does not get through, and redirects are not followed.
"""
import http.client
import ipaddress
import socket
import urllib.parse
import urllib.request

REFUSED = 'Could not reach that Odoo address.'


def _addresses(host, port):
    """The public IP addresses of ``host``; ValueError when any of them is not public."""
    found = [info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
    for address in found:
        ip = ipaddress.ip_address(address.split('%')[0])
        ip = getattr(ip, 'ipv4_mapped', None) or ip
        if not ip.is_global or ip.is_multicast:
            raise ValueError(REFUSED)
    if not found:
        raise ValueError(REFUSED)
    return found


def check_public(url):
    parts = urllib.parse.urlsplit(url or '')
    if parts.scheme != 'https' or not parts.hostname:
        raise ValueError(REFUSED)
    _addresses(parts.hostname, parts.port or 443)


def _connect(address, *args, **kw):
    host, port = address
    return socket.create_connection((_addresses(host, port)[0], port), *args, **kw)


class _Connection(http.client.HTTPSConnection):
    def __init__(self, *args, **kw):
        super().__init__(*args, **kw)
        self._create_connection = _connect


class _Handler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_Connection, req)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kw):
        return None


def open_public(req, timeout=20):
    """urlopen for an address typed by a user."""
    check_public(req.full_url)
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _Handler, _NoRedirect).open(req, timeout=timeout)
