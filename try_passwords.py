#!/usr/bin/env python3
"""
try_passwords.py — iterate over passwords from a file and run: python find_access.py {password}

Defaults:
  - Password list file: pass.txt  (one password per line)
  - Target checker:     find_access.py (must be alongside this script, or give --script path)
  - Stops on first success (configurable with --no-stop-on-first)
  - Simple, configurable success-detection heuristics

Usage examples:
  python try_passwords.py
  python try_passwords.py --file pass.txt --script find_access.py --sleep 0.25 --verbose
  python try_passwords.py --success-pattern "access granted" --success-pattern "unlocked"
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

def parse_args():
    p = argparse.ArgumentParser(description="Brute-try passwords from a list using a local checker script.")
    p.add_argument("--file", "-f", default="rockyou.txt", help="Path to password list (default: pass.txt)")
    p.add_argument("--script", "-s", default="find_access.py", help="Path to the checker script (default: find_access.py)")
    p.add_argument("--python", "-p", default=sys.executable, help="Python executable to run the checker (default: current)")
    p.add_argument("--sleep", "-t", type=float, default=0.0, help="Sleep seconds between attempts (default: 0)")
    p.add_argument("--no-stop-on-first", action="store_true", help="Do NOT stop on first success (default: stop when found)")
    p.add_argument("--verbose", "-v", action="store_true", help="Print each attempt and outputs")
    p.add_argument("--success-pattern", action="append", default=[], help="Substring (case-insensitive) that indicates success. Can repeat.")
    p.add_argument("--fail-pattern", action="append", default=[], help="Substring (case-insensitive) that indicates failure. Can repeat.")
    return p.parse_args()

def load_passwords(path: Path):
    if not path.exists():
        sys.exit(f"[!] Password file not found: {path}")
    lines = [ln.strip() for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines()]
    return [ln for ln in lines if ln]  # drop blanks

def looks_success(stdout: str, stderr: str, returncode: int, success_patterns, fail_patterns):
    text = (stdout or "") + "\n" + (stderr or "")
    low = text.lower()

    # User-provided success patterns take precedence if any were supplied
    if success_patterns:
        if any(pat.lower() in low for pat in success_patterns):
            return True

    # Heuristics: common success hints from CTF/login unlockers
    heuristics = [
        "access granted",
        "unlocked",
        "success",
        "correct password",
        "flag{",  # common CTF style
        "ctf{",
        "you are in",
        "welcome",
    ]
    if any(p in low for p in heuristics):
        return True

    # If explicit fail patterns are present, use them as negative signals
    if fail_patterns and any(pat.lower() in low for pat in fail_patterns):
        return False

    # If script signals via return code
    if returncode == 0 and "invalid" not in low and "unauthorized" not in low and "failed" not in low:
        # Try treating zero exit as success unless obvious failure words appear
        return True

    return False

def main():
    args = parse_args()

    pwd_file = Path(args.file)
    script = Path(args.script)

    passwords = load_passwords(pwd_file)

    print(f"[*] Loaded {len(passwords)} passwords from {pwd_file}")
    print(f"[*] Using checker: {script} (python: {args.python})")
    if args.sleep:
        print(f"[*] Sleeping {args.sleep}s between attempts")
    if args.success_pattern:
        print(f"[*] Success patterns: {args.success_pattern}")
    if args.fail_pattern:
        print(f"[*] Fail patterns: {args.fail_pattern}")

    found_any = False
    found_list = []

    for i, pw in enumerate(passwords, 1):
        cmd = [args.python, str(script), pw]
        if args.verbose:
            print(f"[{i}/{len(passwords)}] Trying: {pw!r}")
        try:
            proc = subprocess.run(
                cmd, capture_output=True, text=True, timeout=60
            )
        except subprocess.TimeoutExpired:
            print(f"[!] Timeout on password {pw!r}; skipping")
            continue
        except FileNotFoundError:
            sys.exit(f"[!] Could not run {cmd}. Is the script path correct?")

        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        if args.verbose:
            if stdout.strip():
                print("  stdout:")
                print("  " + "\n  ".join(stdout.splitlines()))
            if stderr.strip():
                print("  stderr:")
                print("  " + "\n  ".join(stderr.splitlines()))
            print(f"  returncode: {proc.returncode}")

        if looks_success(stdout, stderr, proc.returncode, args.success_pattern, args.fail_pattern):
            print(f"[+] SUCCESS with password: {pw}")
            found_any = True
            found_list.append(pw)
            # Save the winning password(s)
            out = Path("found_passwords.txt")
            mode = "a" if out.exists() else "w"
            with out.open(mode, encoding="utf-8") as f:
                f.write(pw + "\n")
            if not args.no_stop_on_first:
                break
        else:
            if args.verbose:
                print("  -> Not a success")

        if args.sleep:
            time.sleep(args.sleep)

    if not found_any:
        print("[-] No working password found (based on current success detection).")
        print("    Tip: Re-run with --verbose and/or add --success-pattern and --fail-pattern hints.")
    else:
        print(f"[+] Done. Saved {len(found_list)} password(s) to found_passwords.txt")

if __name__ == "__main__":
    main()
