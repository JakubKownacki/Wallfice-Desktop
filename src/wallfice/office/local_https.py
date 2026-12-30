"""Ephemeral HTTPS for QR pairing. Private keys never go into the profile."""
import datetime
import ipaddress
import ssl
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import guard


def address_for_session(address):
    ip = ipaddress.IPv4Address(address)
    if not ip.is_private or ip.is_unspecified or ip.is_multicast or ip.is_reserved:
        raise ValueError("Wybierz adres komputera w zaufanej sieci lokalnej.")
    if not ip.is_loopback and guard.offline:
        raise ValueError("Tryb offline jest włączony. Zmień ustawienia prywatności przed parowaniem.")
    return ip


def certificate(address):
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    ip = address_for_session(address)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Wallfice")])
    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5))
            .not_valid_after(now + datetime.timedelta(hours=1))
            .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip)]), False)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), True)
            .add_extension(x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), False)
            .sign(key, hashes.SHA256()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    public = cert.public_bytes(serialization.Encoding.PEM)
    with tempfile.TemporaryDirectory() as td:
        file = Path(td) / "session.pem"
        file.write_bytes(key.private_bytes(serialization.Encoding.PEM,
                          serialization.PrivateFormat.PKCS8, serialization.NoEncryption()) + public)
        ctx.load_cert_chain(str(file))
    return ctx, cert.fingerprint(hashes.SHA256()).hex(":"), public.decode("ascii")


class MobileHandler(BaseHTTPRequestHandler):
    def send_error(self, code, message=None, explain=None):
        # Drain only a small pending body so a TLS close does not discard the error.
        self.close_connection = True
        try:
            self.request.settimeout(0.25)
            if self.command == "POST" and not getattr(self, "received", False):
                size = int(self.headers.get("Content-Length", "0"))
                if 0 < size <= 65536:
                    self.rfile.read(size)
        except (OSError, ValueError, AttributeError):
            pass
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.send_header("Connection", "close")
        self.end_headers()


class MobileServer(ThreadingHTTPServer):
    """Handshake on a worker, so closing the dialog never waits for a new client."""
    def __init__(self, address, handler):
        self.context, self.fingerprint, self.public_certificate = certificate(address)
        super().__init__((str(address), 0), handler)

    def process_request_thread(self, request, client_address):
        try:
            address_for_session(self.server_address[0])
            request.settimeout(12)
            with self.context.wrap_socket(request, server_side=True) as conn:
                self.finish_request(conn, client_address)
        except (OSError, ValueError):
            # A cancelled pairing or disconnected phone needs no UI action.
            pass
        finally:
            request.close()
