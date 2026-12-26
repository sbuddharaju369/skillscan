import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import __version__
from . import analyzer, diff, loader, policy, registry, transpile
from . import report as report_mod, signing

EXIT_CODES = {"PASS": 0, "WARN": 1, "FAIL": 2}

BOSS_DIRS = {
    "openclaw": "~/.openclaw/skills",
    "claude": "~/.claude/skills",
    "opencode": "~/.config/opencode/skill",
}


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


def cmd_policy_init(args) -> int:
    out = Path(args.out) if args.out else Path("policy.json")
    out.write_text(json.dumps(policy.DEFAULT_POLICY, indent=2) + "\n")
    print(f"policy written: {out}")
    print(f"  deny:  {policy.DEFAULT_POLICY['deny']}")
    print(f"  allow: {policy.DEFAULT_POLICY['allow']} (empty = allow all not denied)")
    return 0


def cmd_check(args) -> int:
    report = json.loads(Path(args.report).read_text())
    pol = policy.load_policy(args.policy)
    result = policy.evaluate(report, pol)
    caps = ", ".join(result["capabilities"]) or "(none)"
    print(f"capabilities: {caps}")
    if result["allowed"]:
        print("policy: PASS")
        return 0
    print("policy: BLOCKED")
    for reason in result["reasons"]:
        print(f"  - {reason}")
    return 2


def _install_target(args) -> Path:
    if args.to in BOSS_DIRS:
        return Path(os.path.expanduser(BOSS_DIRS[args.to]))
    return Path(os.path.expanduser(args.to))


def cmd_install(args) -> int:
    reg = registry.Registry(args.registry)
    entry = reg.find(args.name)
    if entry is None:
        print(f"no registry entry for {args.name!r}; available:", file=sys.stderr)
        for e in reg.index().get("reports", []):
            print(f"  - {e['slug']}", file=sys.stderr)
        return 2
    index = reg.index()
    report_bytes = reg.fetch_bytes(reg.resolve(entry["report_url"]))
    sig_bytes = reg.fetch_bytes(reg.resolve(entry["sig_url"]))
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "report.json").write_bytes(report_bytes)
        (tmp / "report.sig").write_bytes(sig_bytes)
        keydir = tmp / "keys"
        keydir.mkdir()
        (keydir / "signing-key.pub.pem").write_bytes(reg.key_bytes(index))
        if not signing.verify_file(tmp / "report.json", tmp / "report.sig", keydir):
            print("BLOCKED: registry signature verification failed", file=sys.stderr)
            return 2
    report = json.loads(report_bytes)
    pol = policy.load_policy(args.policy)
    result = policy.evaluate(report, pol)
    if not result["allowed"]:
        print("BLOCKED by policy:")
        for reason in result["reasons"]:
            print(f"  - {reason}")
        return 2
    dest_root = _install_target(args)
    dest_root.mkdir(parents=True, exist_ok=True)
    target = dest_root / entry["slug"]
    if target.exists():
        print(f"error: {target} already exists; remove it or choose another --to", file=sys.stderr)
        return 2
    print(f"install {entry['slug']} [{entry['verdict']}] -> {target}")
    if not args.yes:
        answer = input("proceed? [y/N] ").strip().lower()
        if answer != "y":
            print("aborted")
            return 1
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "repo"
        clone = subprocess.run(
            ["git", "clone", "--quiet", entry["source_remote"], str(repo)],
            capture_output=True, text=True,
        )
        if clone.returncode != 0:
            print(f"clone failed: {clone.stderr.strip()}", file=sys.stderr)
            return 2
        subprocess.run(
            ["git", "-C", str(repo), "checkout", "--quiet", entry["source_commit"]],
            check=True, capture_output=True,
        )
        src = repo if entry.get("source_subdir", ".") == "." else repo / entry["source_subdir"]
        shutil.copytree(src, target)
    lock_path = dest_root / "skillscan.lock"
    lock = json.loads(lock_path.read_text()) if lock_path.exists() else {}
    lock[entry["slug"]] = {
        "name": entry["name"],
        "remote": entry["source_remote"],
        "commit": entry["source_commit"],
        "digest": entry["digest"],
        "verdict": entry["verdict"],
    }
    lock_path.write_text(json.dumps(lock, indent=2, sort_keys=True) + "\n")
    caps = ", ".join(report["capabilities"]) or "(none)"
    print(f"installed:   {target}")
    print(f"pinned at:   {entry['source_commit'][:12]} ({entry['source_remote']})")
    print(f"capabilities: {caps}")
    print(f"lock file:   {lock_path}")
    return 0


def cmd_diff(args) -> int:
    old = json.loads(Path(args.old).read_text())
    new = json.loads(Path(args.new).read_text())
    d = diff.diff_reports(old, new)
    print(diff.render(d))
    return 1 if d["changed"] else 0


def cmd_init(args) -> int:
    if not args.name:
        print("error: --name is required", file=sys.stderr)
        return 2
    manifest = transpile.init_skill(args.path, args.name, args.description or "")
    print(f"skill scaffolded: {Path(args.path).resolve()}")
    print(f"manifest:         {manifest}")
    return 0


def cmd_normalize(args) -> int:
    out = transpile.normalize(args.path, args.out)
    manifest = json.loads(out.read_text())
    print(f"manifest written: {out}")
    print(f"capabilities:     {', '.join(manifest['capabilities']) or '(none)'}")
    return 0


def cmd_build(args) -> int:
    out = transpile.build(args.manifest, args.target, args.out)
    print(f"built {args.target} target: {out}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="skillscan",
        description="Audits agent skills/MCP servers, produces signed nutrition labels, installs from a verified registry.",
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

    p_policy = sub.add_parser("policy", help="manage install policies")
    p_policy_sub = p_policy.add_subparsers(dest="action", required=True)
    p_policy_init = p_policy_sub.add_parser("init", help="write a starter policy.json")
    p_policy_init.add_argument("--out", help="output path (default: ./policy.json)")
    p_policy_init.set_defaults(func=cmd_policy_init)

    p_check = sub.add_parser("check", help="check a report against a policy")
    p_check.add_argument("report", help="path to a .skillscan.json report")
    p_check.add_argument("--policy", help="policy file (default: ./policy.json if present)")
    p_check.set_defaults(func=cmd_check)

    p_diff = sub.add_parser("diff", help="diff two reports (capability drift)")
    p_diff.add_argument("old", help="path to the older .skillscan.json report")
    p_diff.add_argument("new", help="path to the newer .skillscan.json report")
    p_diff.set_defaults(func=cmd_diff)

    p_install = sub.add_parser("install", help="verify, policy-check, and install a skill from the registry")
    p_install.add_argument("name", help="skill slug or name from the registry index")
    p_install.add_argument("--to", required=True, help="boss preset (openclaw|claude|opencode) or a directory path")
    p_install.add_argument("--registry", default=registry.DEFAULT_REGISTRY, help="registry index URL or local dir")
    p_install.add_argument("--policy", help="policy file (default: ./policy.json if present)")
    p_install.add_argument("--yes", action="store_true", help="skip the confirmation prompt")
    p_install.set_defaults(func=cmd_install)

    p_init = sub.add_parser("init", help="scaffold a new skill from a neutral manifest")
    p_init.add_argument("path", help="directory to create")
    p_init.add_argument("--name", help="skill name")
    p_init.add_argument("--description", help="one-line description")
    p_init.set_defaults(func=cmd_init)

    p_normalize = sub.add_parser("normalize", help="derive a neutral manifest from an existing skill")
    p_normalize.add_argument("path", help="existing skill directory")
    p_normalize.add_argument("--out", help="manifest output path (default: <path>/skill.manifest.json)")
    p_normalize.set_defaults(func=cmd_normalize)

    p_build = sub.add_parser("build", help="build a skill for a boss from its neutral manifest")
    p_build.add_argument("manifest", help="path to skill.manifest.json")
    p_build.add_argument("--target", required=True, choices=transpile.TARGETS)
    p_build.add_argument("--out", default="dist", help="output root (default: ./dist)")
    p_build.set_defaults(func=cmd_build)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except (ValueError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
