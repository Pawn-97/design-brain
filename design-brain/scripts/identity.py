"""The designer's real name.

Order: `Name` in personal/profile.md (written at onboarding and confirmed by the designer), then the
computer account's full name (macOS `id -F`, the passwd full-name field on Linux), then git's user.name,
then the login name. The dashboard greeting and roadmap matching both use it; roadmap matching
also accepts the `Aliases` listed in the profile.

Usage: python3 identity.py            print the detected account name
       python3 identity.py <folder>   print the name the dashboard will use for that workspace
"""
import getpass
import os
import re
import subprocess
import sys

PLACEHOLDER = re.compile(r"^(—|-|<.*>|tbd|todo)?$", re.I)


def _run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def account_name():
    """Full name of the computer account, as close to the person's real name as the system knows."""
    if sys.platform == "darwin":
        n = _run(["id", "-F"])
        if n:
            return n
    try:
        import pwd
        gecos = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0].strip()
        if gecos:
            return gecos
    except (ImportError, KeyError):
        pass
    n = _run(["git", "config", "--global", "user.name"])
    if n:
        return n
    try:
        return getpass.getuser()
    except Exception:
        return ""


def profile_name(root):
    path = os.path.join(root, "personal/profile.md")
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        m = re.search(r"^- Name: ?(.*)$", f.read(), re.M)
    name = m.group(1).strip() if m else ""
    return "" if PLACEHOLDER.match(name) else name


def profile_aliases(root):
    """Other names the designer goes by on the roadmap and in chats: `- Aliases:` in personal/profile.md, comma-separated."""
    path = os.path.join(root, "personal/profile.md")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        m = re.search(r"^- Aliases: ?(.*)$", f.read(), re.M)
    parts = re.split(r"[,，;；]", m.group(1)) if m else []
    return [a.strip() for a in parts if a.strip() and not PLACEHOLDER.match(a.strip())]


def workspace_name(root):
    return profile_name(root) or account_name()


if __name__ == "__main__":
    print(workspace_name(sys.argv[1]) if len(sys.argv) > 1 else account_name())
