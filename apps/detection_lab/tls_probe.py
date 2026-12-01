"""
Local TLS fingerprint capture for the Detection Lab.
Runs an ephemeral loopback TLS listener, captures the ClientHello of both
the probe browser and the platform's Python HTTP stack, and compares them.
Observation only: nothing is spoofed or rewritten.
"""

import datetime
import ipaddress
import os
import socket
import ssl
import tempfile
import threading
import urllib.request

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

_EXTENSION_NAMES = {
    0: 'server_name', 16: 'alpn', 43: 'supported_versions', 51: 'key_share',
    10: 'supported_groups', 13: 'signature_algorithms', 35: 'session_ticket',
    11: 'ec_point_formats', 23: 'extended_master_secret',
}


def _generate_self_signed():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'detection-lab-probe')])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([
                x509.DNSName('localhost'),
                x509.IPAddress(ipaddress.ip_address('127.0.0.1')),
            ]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    return key, cert


def parse_client_hello(data: bytes) -> dict | None:
    """Minimal TLS ClientHello parser: ciphers, extensions, ALPN, versions."""
    try:
        if data[0] != 0x16:
            return None
        hs_len = int.from_bytes(data[6:9], 'big')
        client_version = data[9:11].hex()
        pos = 11 + 32
        sid_len = data[pos]
        pos += 1 + sid_len
        cs_len = int.from_bytes(data[pos:pos + 2], 'big')
        pos += 2
        ciphers = [data[i:i + 2].hex() for i in range(pos, pos + cs_len, 2)]
        pos += cs_len
        comp_len = data[pos]
        pos += 1 + comp_len
        ext_total = int.from_bytes(data[pos:pos + 2], 'big')
        pos += 2
        ext_end = pos + ext_total
        extensions, alpn, versions = [], [], []
        while pos + 4 <= ext_end:
            etype = int.from_bytes(data[pos:pos + 2], 'big')
            elen = int.from_bytes(data[pos + 2:pos + 4], 'big')
            edata = data[pos + 4:pos + 4 + elen]
            pos += 4 + elen
            extensions.append(_EXTENSION_NAMES.get(etype, hex(etype)))
            if etype == 16 and elen >= 2:
                list_len = int.from_bytes(edata[0:2], 'big')
                i = 2
                while i + 1 < 2 + list_len and i < len(edata):
                    nlen = edata[i]
                    alpn.append(edata[i + 1:i + 1 + nlen].decode('latin1'))
                    i += 1 + nlen
            elif etype == 43 and elen >= 2:
                versions = [edata[i:i + 2].hex() for i in range(1, len(edata) - 1, 2)]
        return {
            'client_version': client_version,
            'tls13': '0304' in versions,
            'ciphers': ciphers,
            'extensions': extensions,
            'alpn': alpn,
        }
    except Exception:
        return None


def _peek_client_hello(conn: socket.socket) -> bytes:
    conn.settimeout(8)
    hello = b''
    for _ in range(20):
        try:
            chunk = conn.recv(65535, socket.MSG_PEEK)
        except (socket.timeout, ConnectionError, OSError):
            break
        if not chunk:
            break
        hello = chunk
        if len(hello) >= 9 and len(hello) >= 5 + int.from_bytes(hello[3:5], 'big'):
            break
    return hello


def _serve_once(sock: socket.socket, server_ctx: ssl.SSLContext, capture: dict, label: str):
    """Accepts exactly one connection: peeks its ClientHello, then completes
    the TLS handshake so the requesting client sees a valid response."""
    try:
        conn, _ = sock.accept()
        hello = _peek_client_hello(conn)
        capture[label] = parse_client_hello(hello)
        tls = server_ctx.wrap_socket(conn, server_side=True)
        tls.settimeout(5)
        try:
            tls.recv(4096)
            tls.sendall(b'HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok')
        except OSError:
            pass
        tls.close()
    except (OSError, ssl.SSLError, ValueError):
        pass


def capture_pair(browser_fetch, timeout: float = 15.0) -> dict:
    """
    Starts an ephemeral loopback TLS listener, captures the ClientHello of the
    browser via the supplied browser_fetch(port) callable, then captures the
    ClientHello of the platform's Python HTTP stack for comparison.
    """
    key, cert = _generate_self_signed()
    cert_dir = tempfile.mkdtemp(prefix='detection_lab_tls_')
    cert_path = os.path.join(cert_dir, 'probe.pem')
    key_path = os.path.join(cert_dir, 'probe.key')
    with open(cert_path, 'wb') as f:
        f.write(cert.public_bytes(serialization.Encoding.PEM))
    with open(key_path, 'wb') as f:
        f.write(key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        ))

    server_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_ctx.load_cert_chain(certfile=cert_path, keyfile=key_path)

    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('127.0.0.1', 0))
    srv.listen(2)
    port = srv.getsockname()[1]

    capture = {'browser': None, 'python': None}
    try:
        t_browser = threading.Thread(
            target=_serve_once, args=(srv, server_ctx, capture, 'browser'), daemon=True
        )
        t_browser.start()
        browser_fetch(port)
        t_browser.join(timeout=timeout)

        if capture['browser'] is None:
            capture['error'] = 'browser ClientHello not captured'
            return capture

        t_python = threading.Thread(
            target=_serve_once, args=(srv, server_ctx, capture, 'python'), daemon=True
        )
        t_python.start()
        py_ctx = ssl._create_unverified_context()
        urllib.request.urlopen(f'https://127.0.0.1:{port}/', context=py_ctx, timeout=10).read()
        t_python.join(timeout=timeout)

        if capture['python'] is None:
            capture['error'] = 'python ClientHello not captured'
    finally:
        srv.close()

    return capture
