import argparse
import json
import sys
from pathlib import Path

from . import __version__
from . import analyzer, loader, report as report_mod, signing

EXIT_CODES = {"PASS": 0, "WARN": 1, "FAIL": 2}


def cmd_audit(args) -> int:
    load_result = loader.load(args.path)
    analysis = analyzer.analyze(args.path, load_result)
    report = report_mod.build_report(load_result, analysis)
    if args.json:
        print(report_mod.to_json(report))
    else:
        print(report_mod.render(report))
    if args.sign or args.out:
        out = Path(args.out) if args.out else Path(f"{load_result['name']}.skillscan.json")
        out.write_text(report_mod.to_json(report) + "\n")
        print(f"report written: {out}")
        if args.sign:
            try:
                sig = signing.sign_file(out)
                print(f"signature:     {sig}")
                print(f"signer key:    {signing.fingerprint() or 'unknown'}")
            except (RuntimeError, FileNotFoundError) as exc:
                print(f"signing skipped: {exc}", file=sys.stderr)
    return EXIT_CODES[report["verdict"]]


def cmd_verify(args) -> int:
    path = Path(args.report)
    sig = Path(args.sig) if args.sig else Path(str(path) + ".sig")
    if not path.exists() or not sig.exists():
        print("report or signature file missing", file=sys.stderr)
        return 2
    keydir = Path(args.keydir) if args.keydir else signing.DEFAULT_KEYDIR
    ok = signing.verify_file(path, sig, keydir)
    if ok:
        body = json.loads(path.read_text())
        digest_ok = report_mod.digest_of(body) == body.get("digest")
        print(f"signature: VERIFIED (digest {'ok' if digest_ok else 'MISMATCH'})")
        print(f"verdict:   {body.get('verdict')} (as signed)")
        return 0 if digest_ok else 1
    print("signature: INVALID — report was tampered with or signed by another key", file=sys.stderr)
    return 2


def cmd_keys(args) -> int:
    keydir = Path(args.dir) if args.dir else signing.DEFAULT_KEYDIR
    priv, pub = signing.generate_keys(keydir)
    print(f"private key: {priv}")
    print(f"public key:  {pub}")
    print(f"key id:      {signing.fingerprint(keydir)}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="skillscan",
        description="Audits agent skills/MCP servers and produces a signed nutrition label.",
    )
    parser.add_argument("--version", action="version", version=f"skillscan {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="scan a skill directory and print its label")
    p_audit.add_argument("path", help="path to a skill directory or SKILL.md file")
    p_audit.add_argument("--json", action="store_true", help="emit JSON instead of the pretty label")
    p_audit.add_argument("--out", help="write the JSON report to this file")
    p_audit.add_argument("--sign", action="store_true", help="sign the written report (requires keys)")
    p_audit.set_defaults(func=cmd_audit)

    p_verify = sub.add_parser("verify", help="verify a signed report")
    p_verify.add_argument("report", help="path to a .skillscan.json report")
    p_verify.add_argument("sig", nargs="?", help="signature path (default: <report>.sig)")
    p_verify.add_argument("--keydir", help="directory holding signing-key.pub.pem (default: ~/.skillscan)")
    p_verify.set_defaults(func=cmd_verify)

    p_keys = sub.add_parser("keys", help="manage signing keys")
    p_keys.add_argument("action", choices=["generate"], help="generate a signing keypair")
    p_keys.add_argument("--dir", help="key directory (default: ~/.skillscan)")
    p_keys.set_defaults(func=cmd_keys)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
