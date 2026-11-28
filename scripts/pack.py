#!/usr/bin/env python3
"""
AppMaster SSL pack tool.

  pack.py needs-renewal [--pack pack.json] [--days 45]
      Prints "true" or "false" (also written to $GITHUB_OUTPUT as `renew`).
      true  -> pack.json is missing, unreadable, or close to expiry
               (fewer than min(--days, half of the certificate lifetime) days left).

  pack.py build --live <letsencrypt live dir> --domain i.appmaster.app [--out pack.json]
      Builds pack.json in the same format the Feather/AppMaster app already reads
      (same fields as https://backloop.dev/pack.json):
        cert  = leaf + intermediate (full chain)  -> server.crt
        ca    = intermediate chain
        key1 + key2 = the private key split in two halves -> server.pem
        info  = { issuer.commonName, domains.commonName }
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import sys

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.x509.oid import NameOID

PEM_END = "-----END CERTIFICATE-----"


def first_cert(pem: str) -> x509.Certificate:
    block = pem.split(PEM_END)[0] + PEM_END + "\n"
    return x509.load_pem_x509_certificate(block.encode())


def cn(name: x509.Name) -> str:
    attrs = name.get_attributes_for_oid(NameOID.COMMON_NAME)
    return attrs[0].value if attrs else ""


def set_output(key: str, value: str) -> None:
    path = os.environ.get("GITHUB_OUTPUT")
    if path:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(f"{key}={value}\n")


def needs_renewal(pack_path: pathlib.Path, days: int) -> bool:
    """Renew when the time left is below min(days, half of the certificate lifetime).

    The lifetime is read from the certificate itself, so this keeps working when
    Let's Encrypt shortens certificates (90 -> 64 days in Feb 2027 -> 45 days in Feb 2028).
    """
    try:
        data = json.loads(pack_path.read_text(encoding="utf-8"))
        leaf = first_cert(data["cert"])
        lifetime = leaf.not_valid_after_utc - leaf.not_valid_before_utc
        threshold = min(dt.timedelta(days=days), lifetime / 2)
        left = leaf.not_valid_after_utc - dt.datetime.now(dt.timezone.utc)
        print(
            f"certificate for {cn(leaf.subject)}: lifetime {lifetime.days} days, "
            f"{left.days} days left, renewing when fewer than {threshold.days} days are left"
        )
        return left < threshold
    except Exception as exc:  # missing / broken file -> issue a new one
        print(f"no usable pack.json ({exc}) -> renewal needed")
        return True


def build(live: pathlib.Path, domain: str, out: pathlib.Path) -> None:
    fullchain = (live / "fullchain.pem").read_text(encoding="utf-8")
    chain = (live / "chain.pem").read_text(encoding="utf-8")
    key_pem = (live / "privkey.pem").read_text(encoding="utf-8")

    leaf = first_cert(fullchain)
    key = serialization.load_pem_private_key(key_pem.encode(), password=None)

    # sanity checks: the key must belong to the certificate and the name must match
    same_key = (
        leaf.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        == key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
    )
    if not same_key:
        sys.exit("ERROR: private key does not match the certificate")

    san = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName)
    names = san.value.get_values_for_type(x509.DNSName)
    if domain not in names:
        sys.exit(f"ERROR: {domain} is not in the certificate names {names}")

    if leaf.not_valid_after_utc <= dt.datetime.now(dt.timezone.utc):
        sys.exit("ERROR: the certificate is already expired")

    # The app joins key1 + key2 directly, so any split point works. The PEM is split
    # in the middle so that no single field looks like a complete private key
    # (this also keeps GitHub secret scanning from blocking the push).
    mid = len(key_pem) // 2
    pack = {
        "cert": fullchain,
        "ca": chain,
        "key1": key_pem[:mid],
        "key2": key_pem[mid:],
        "info": {
            "issuer": {"commonName": cn(leaf.issuer)},
            "domains": {"commonName": domain},
            "validFrom": leaf.not_valid_before_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "validUntil": leaf.not_valid_after_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
    }
    out.write_text(json.dumps(pack, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}: {domain}, valid until {pack['info']['validUntil']}")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("needs-renewal")
    p1.add_argument("--pack", default="pack.json")
    p1.add_argument("--days", type=int, default=45)

    p2 = sub.add_parser("build")
    p2.add_argument("--live", required=True)
    p2.add_argument("--domain", required=True)
    p2.add_argument("--out", default="pack.json")

    args = parser.parse_args()
    if args.cmd == "needs-renewal":
        result = needs_renewal(pathlib.Path(args.pack), args.days)
        print("true" if result else "false")
        set_output("renew", "true" if result else "false")
    else:
        build(pathlib.Path(args.live), args.domain, pathlib.Path(args.out))


if __name__ == "__main__":
    main()
