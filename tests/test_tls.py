"""TLS trust for the URO API (www.uro.si).

Since late 2025 www.uro.si serves a certificate from "GoDaddy TLS Intermediate
CA DV - R1v1" without sending that intermediate, and the intermediate chains to
"GoDaddy TLS Root CA - R1", which is not in certifi / Mozilla's root store yet.
Python therefore cannot verify the site. The integration bundles both certs.
"""

import hashlib
import importlib.util
import socket
import ssl
from pathlib import Path

import pytest

TLS_PY = Path(__file__).parents[1] / "custom_components" / "tarifni_semafor" / "tls.py"
HOST = "www.uro.si"

ROOT_SHA256 = "25cf3da8e9b97addbf92543c2b82527c8a4e2cff2062a6483040d4b64ace719f"
INTERMEDIATE_SHA256 = "7a43bc7747d0633fbd90ff900c9242417c027dbdca05af72da9a70e3518dbe2e"


def load_tls():
    """Load tls.py on its own, without importing the HA-dependent package."""
    spec = importlib.util.spec_from_file_location("tarifni_semafor_tls", TLS_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def handshake(context: ssl.SSLContext) -> None:
    with socket.create_connection((HOST, 443), timeout=10) as sock:
        with context.wrap_socket(sock, server_hostname=HOST):
            pass


def test_bundle_holds_exactly_the_godaddy_r1_root_and_intermediate():
    tls = load_tls()
    ders = [
        ssl.PEM_cert_to_DER_cert(block.strip() + "\n-----END CERTIFICATE-----\n")
        for block in tls.URO_CA_PEM.split("-----END CERTIFICATE-----")
        if "BEGIN CERTIFICATE" in block
    ]
    assert sorted(hashlib.sha256(d).hexdigest() for d in ders) == sorted(
        [ROOT_SHA256, INTERMEDIATE_SHA256]
    )


@pytest.mark.network
def test_bundled_context_verifies_uro_si():
    tls = load_tls()
    handshake(tls.build_ssl_context())


@pytest.mark.network
def test_bundled_context_still_rejects_wrong_hostname():
    tls = load_tls()
    context = tls.build_ssl_context()
    with socket.create_connection((HOST, 443), timeout=10) as sock:
        with pytest.raises(ssl.SSLCertVerificationError):
            with context.wrap_socket(sock, server_hostname="example.com"):
                pass
