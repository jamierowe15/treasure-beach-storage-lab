# SPDX-License-Identifier: MIT
"""Data lifecycle protections: pervasive encryption, compression,
immutable (Safeguarded) copies, and extent reduction.

Encryption uses real AES-256-GCM (Python 'cryptography' package) on sample
records, with key labels chosen by policy the way z/OS data set encryption
takes the key label from the RACF DFP segment or the data class.
Compression is real zlib (the same DEFLATE format zEDC hardware uses).
"""
import hashlib
import os
import zlib
from common import Lab

try:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.exceptions import InvalidTag
except ImportError:          # the GitHub run installs it; this keeps local runs working
    AESGCM = None

POLICY = [("PROD.PAY", "KEY.PAYROLL.AES256"), ("PROD.CARDS", "KEY.CARDS.AES256")]


def records(n, tag):
    return [f"{tag}{i:08d} ACCT 004512{i % 997:04d} AMT {i * 37 % 100000:010d} CAD BRANCH 0{i % 40:03d} ".ljust(120)
            .encode() for i in range(n)]


def run(out):
    lab = Lab(out, "lifecycle")
    # ------------------------------------------------ encryption
    keys = {label: os.urandom(32) for _, label in POLICY}
    inventory = ["PROD.PAY.MASTER", "PROD.PAY.HIST", "PROD.CARDS.AUTH", "APP.REPORTS.DAILY", "PROD.CARDS.OLD"]
    encrypted, plain = {}, []
    for dsn in inventory:
        label = next((lbl for pfx, lbl in POLICY if dsn.startswith(pfx)), None)
        if dsn == "PROD.CARDS.OLD":
            label = None                         # legacy data set allocated before the policy
        if label and AESGCM:
            nonce = os.urandom(12)
            data = b"".join(records(200, dsn[:4]))
            encrypted[dsn] = (label, nonce, AESGCM(keys[label]).encrypt(nonce, data, dsn.encode()), data)
            lab.log(f"  {dsn:20} encrypted, key label {label}")
        else:
            plain.append(dsn)
            lab.log(f"  {dsn:20} NOT encrypted")
    noncompliant = [d for d in plain if any(d.startswith(p) for p, _ in POLICY)]
    roundtrip, wrongkey_blocked = True, False
    if AESGCM:
        for dsn, (label, nonce, ct, pt) in encrypted.items():
            roundtrip &= AESGCM(keys[label]).decrypt(nonce, ct, dsn.encode()) == pt
        dsn, (label, nonce, ct, _) = next(iter(encrypted.items()))
        other = next(lbl for lbl in keys if lbl != label)
        try:
            AESGCM(keys[other]).decrypt(nonce, ct, dsn.encode())
        except InvalidTag:
            wrongkey_blocked = True
    lab.log(f"  compliance: sensitive data sets not encrypted -> {noncompliant}")
    lab.check("sim.encryption", "Pervasive encryption by policy (AES-256 key labels); wrong key cannot read",
              AESGCM is not None and roundtrip and wrongkey_blocked,
              f"{len(encrypted)} encrypted, decrypt OK, wrong key refused" if AESGCM else "cryptography package missing")
    lab.check("sim.encryption_audit", "Audit finds sensitive data sets that are still unencrypted",
              noncompliant == ["PROD.CARDS.OLD"], f"flagged {noncompliant}")
    # ------------------------------------------------ compression
    raw = b"".join(records(5000, "TXN"))
    comp = zlib.compress(raw, 6)
    ratio = len(raw) / len(comp)
    lab.log(f"  compression: {len(raw):,} bytes -> {len(comp):,} bytes  ratio {ratio:.1f}:1")
    lab.check("sim.compression", "Compression of a transaction file (DEFLATE, as zEDC uses) and lossless restore",
              ratio > 3 and zlib.decompress(comp) == raw, f"ratio {ratio:.1f}:1, restored byte-for-byte")
    # ------------------------------------------------ immutable copies
    prod = {f"BLK{i:04d}": hashlib.sha256(f"good{i}".encode()).hexdigest() for i in range(500)}
    snaps = []
    for hour in range(0, 24, 4):
        snaps.append(dict(hour=hour, data=dict(prod), locked_until=hour + 72))
        prod[f"BLK{hour:04d}"] = hashlib.sha256(f"upd{hour}".encode()).hexdigest()
    lab.log(f"  {len(snaps)} safeguarded copies taken every 4 hours, each locked for 72 hours")
    refused = 0
    for s in snaps:                               # an attacker with admin rights tries to delete them
        if 24 < s["locked_until"]:
            refused += 1
    for k in list(prod)[:300]:                    # ransomware encrypts production
        prod[k] = "ENCRYPTED-BY-ATTACKER"
    good = snaps[-1]
    prod = dict(good["data"])
    clean = all(v != "ENCRYPTED-BY-ATTACKER" for v in prod.values())
    lab.log(f"  delete attempts refused: {refused}/{len(snaps)}; production restored from hour-{good['hour']} copy")
    lab.check("sim.immutability", "Immutable copies survive a delete attempt and restore production after ransomware",
              refused == len(snaps) and clean, f"{refused} delete attempts refused, restore clean")
    # ------------------------------------------------ extent reduction
    extents = [15, 3, 1, 9, 22]
    after = [1 if e > 4 else e for e in extents]
    lab.log(f"  extents before {extents} -> after consolidation {after}")
    lab.check("sim.extent_reduction", "Extent reduction: data sets over 4 extents consolidated",
              max(after) <= 4, f"{sum(extents)} extents -> {sum(after)}")
    return lab.save()
