import os
import subprocess
from pathlib import Path

DEFAULT_KEYDIR = Path.home() / ".skillscan"


def _openssl(args: list) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["openssl", *args], capture_output=True, text=True
    )


def generate_keys(keydir: Path = DEFAULT_KEYDIR):
    keydir.mkdir(parents=True, exist_ok=True)
    priv = keydir / "signing-key.pem"
    pub = keydir / "signing-key.pub.pem"
    if priv.exists() and pub.exists():
        return priv, pub
    if _openssl(["genpkey", "-algorithm", "ed25519", "-out", str(priv)]).returncode != 0:
        if _openssl(["genrsa", "-out", str(priv), "3072"]).returncode != 0:
            raise RuntimeError("openssl key generation failed")
    if _openssl(["pkey", "-in", str(priv), "-pubout", "-out", str(pub)]).returncode != 0:
        _openssl(["rsa", "-in", str(priv), "-pubout", "-out", str(pub)])
    os.chmod(priv, 0o600)
    return priv, pub


def sign_file(path: Path, keydir: Path = DEFAULT_KEYDIR) -> Path:
    priv = keydir / "signing-key.pem"
    if not priv.exists():
        raise FileNotFoundError("no signing key; run 'skillscan keys generate' first")
    sig = Path(str(path) + ".sig")
    raw = _openssl(
        ["pkeyutl", "-sign", "-inkey", str(priv), "-rawin", "-in", str(path), "-out", str(sig)]
    )
    if raw.returncode == 0:
        return sig
    result = _openssl(
        ["dgst", "-sha256", "-sign", str(priv), "-out", str(sig), str(path)]
    )
    if result.returncode != 0:
        raise RuntimeError(f"signing failed: {result.stderr.strip()}")
    return sig


def verify_file(path: Path, sig: Path, keydir: Path = DEFAULT_KEYDIR) -> bool:
    pub = keydir / "signing-key.pub.pem"
    if not pub.exists():
        raise FileNotFoundError("no public key found")
    raw = _openssl(
        [
            "pkeyutl", "-verify", "-pubin", "-inkey", str(pub), "-rawin",
            "-in", str(path), "-sigfile", str(sig),
        ]
    )
    if raw.returncode == 0:
        return True
    result = _openssl(
        [
            "dgst", "-sha256", "-verify", str(pub),
            "-signature", str(sig), str(path),
        ]
    )
    return result.returncode == 0


def fingerprint(keydir: Path = DEFAULT_KEYDIR) -> str:
    import hashlib

    pub = keydir / "signing-key.pub.pem"
    if not pub.exists():
        return ""
    result = subprocess.run(
        ["openssl", "pkey", "-pubin", "-in", str(pub), "-outform", "DER"],
        capture_output=True,
    )
    if result.returncode != 0 or not result.stdout:
        return ""
    return "sha256:" + hashlib.sha256(result.stdout).hexdigest()[:32]
