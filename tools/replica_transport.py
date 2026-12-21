"""Bounded etcd client transport. Plain HTTP is confined to the local lab."""
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPSConnection
from pathlib import Path
import ssl


@dataclass(frozen=True)
class Endpoint:
    host: str
    port: int
    tls: ssl.SSLContext | None

    def connect(self):
        if not 1 <= self.port <= 65535:
            raise ValueError("invalid endpoint port")
        if self.tls is not None:
            return HTTPSConnection(self.host, self.port, timeout=3, context=self.tls)
        if self.host != "127.0.0.1":
            raise ValueError("plaintext is restricted to loopback")
        return HTTPConnection(self.host, self.port, timeout=3)


def secure(host, port, ca, cert, private):
    context = ssl.create_default_context(cafile=str(ca))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile=str(cert), keyfile=str(private))
    return Endpoint(host, port, context)


def connection(endpoint):
    if isinstance(endpoint, int):  # Existing loopback-only fixture API.
        endpoint = Endpoint("127.0.0.1", endpoint, None)
    return endpoint.connect()


def arguments(parser):
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--ca", type=Path, help="trusted etcd CA")
    parser.add_argument("--client-cert", type=Path)
    parser.add_argument("--client-key", type=Path)


def from_args(args):
    tls = (args.ca, args.client_cert, args.client_key)
    if any(tls):
        if not all(tls):
            raise ValueError("mutual TLS requires --ca, --client-cert and --client-key")
        return secure(args.host, args.port, *tls)
    if args.host != "127.0.0.1":
        raise ValueError("a remote endpoint requires mutual TLS")
    return Endpoint(args.host, args.port, None)
