import argparse
from hashlib import file_digest
import json
from pathlib import Path
import re
import subprocess


_DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "web" / "admin-web"
_COMMIT = re.compile(r"[0-9a-f]{40}")
_PIN = re.compile(r"^commit: ([0-9a-f]{40})$", re.MULTILINE)
_SHA256 = re.compile(r"[0-9a-f]{64}")
_PAGES = ("index.html", "gacha.html")
_GACHA_SCRIPT = re.compile(r'<script(?: type="module")?>.*?</script>', re.DOTALL)
_RESOURCE_ATTR = re.compile(
    r'''(?<![A-Za-z0-9_-])(src|href)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))''',
    re.IGNORECASE,
)


def _read_pin(root: Path) -> tuple[str | None, str | None]:
    try:
        pins = _PIN.findall((root / "SOURCE.md").read_text(encoding="utf-8"))
    except (OSError, UnicodeError):
        return None, "SOURCE.md is missing or unreadable"
    if len(pins) != 1:
        return None, "SOURCE.md must contain exactly one commit: <40-hex> line"
    return pins[0], None


def _is_hex(value, pattern: re.Pattern) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _reject_json_constant(value: str) -> None:
    raise ValueError(value)


def _read_build_info(app: Path) -> tuple[dict | None, str | None]:
    try:
        raw = (app / "build-info.json").read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None, "app/build-info.json is missing or unreadable"
    try:
        info = json.loads(raw, parse_constant=_reject_json_constant)
    except (ValueError, RecursionError):
        return None, "app/build-info.json is not valid JSON"
    if not isinstance(info, dict):
        return None, "app/build-info.json must contain an object"
    if info.get("schema") != 1 or isinstance(info["schema"], bool):
        return None, "app/build-info.json must have schema 1"
    if not _is_hex(info.get("commit"), _COMMIT):
        return None, "app/build-info.json must have a 40-hex commit"
    if info.get("dirty") is not False:
        return None, "app/build-info.json must have dirty: false"
    files = info.get("files")
    if not isinstance(files, dict) or not all(_is_hex(value, _SHA256) for value in files.values()):
        return None, "app/build-info.json files must map paths to lowercase SHA-256 digests"
    return info, None


def _raise(error: OSError) -> None:
    raise error


def _check_files(app: Path, expected: dict[str, str]) -> list[str]:
    try:
        actual = {}
        for directory, _, names in app.walk(on_error=_raise):
            for name in names:
                path = directory / name
                key = path.relative_to(app).as_posix()
                if key != "build-info.json":
                    actual[key] = path
    except OSError:
        return ["app/ is missing or unreadable"]

    problems = [f"missing file {name!r}" for name in sorted(expected.keys() - actual.keys())]
    problems.extend(f"extra file {name!r}" for name in sorted(actual.keys() - expected.keys()))
    for name in sorted(expected.keys() & actual.keys()):
        try:
            with actual[name].open("rb") as stream:
                digest = file_digest(stream, "sha256").hexdigest()
        except OSError:
            problems.append(f"unreadable file {name!r}")
            continue
        if digest != expected[name]:
            problems.append(f"SHA-256 mismatch for {name!r}")
    return problems


def _read_pages(app: Path) -> tuple[dict[str, str], list[str]]:
    pages = {}
    problems = []
    for name in _PAGES:
        try:
            pages[name] = (app / name).read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            problems.append(f"app/{name} is missing or unreadable")
    return pages, problems


def _check_meta(pages: dict[str, str], pin: str) -> list[str]:
    tag = f'<meta name="obs-admin-commit" content="{pin}">'
    return [
        f"app/{name} must contain the pinned commit meta tag exactly once"
        for name, html in pages.items()
        if html.count(tag) != 1
    ]


def _check_repo(repo: Path, pin: str) -> str | None:
    def git(*args):
        return subprocess.run(
            ["git", "-C", str(repo), *args], capture_output=True, encoding="utf-8", errors="replace",
        )

    try:
        if git("rev-parse", "--git-dir").returncode:
            return f"cannot read git repository at {str(repo)!r}"
        main = git("rev-parse", "refs/heads/main")
        if main.returncode:
            return "repository has no refs/heads/main"
        if git("cat-file", "-e", f"{pin}^{{commit}}").returncode:
            return f"OBS pin {pin} is not a commit in the repository"
    except (OSError, ValueError) as error:
        return f"cannot run git: {str(error)!r}"

    head = main.stdout.strip()
    if pin != head:
        return f"stale: main is {head}, OBS pins {pin}"
    return None


def _resource_values(html: str):
    for match in _RESOURCE_ATTR.finditer(html):
        attr, *values = match.groups()
        value = next(value for value in values if value is not None)
        yield attr.lower(), value.strip()


def _check_index(html: str) -> list[str]:
    scripts = list(re.finditer(r"<script\b[^>]*>", html, re.IGNORECASE))
    if not scripts:
        return ["index.html: no script"]
    problems = []
    if any(not re.search(r"(?<![A-Za-z0-9_-])src\s*=", script[0], re.IGNORECASE) for script in scripts):
        problems.append("index.html: inline script")
    first = scripts[0]
    head_end = re.search(r"</head\s*>", html, re.IGNORECASE)
    if (
        not re.search(r'(?<![A-Za-z0-9_-])src="/admin/static/obc-corner\.js"', first[0])
        or re.search(r'''(?<![A-Za-z0-9_-])type\s*=\s*["']?module''', first[0], re.IGNORECASE)
    ):
        problems.append("index.html: first script must be the classic /admin/static/obc-corner.js")
    elif head_end is None or first.start() > head_end.start():
        problems.append("index.html: obc-corner.js is not in <head>")
    for tag in re.finditer(r"<(?:script|link)\b[^>]*>", html, re.IGNORECASE):
        for _, value in _resource_values(tag[0]):
            if not value.startswith(("/admin/static/", "data:")):
                problems.append(f"index.html: loads {value!r} outside /admin/static/")
    return problems


def _check_gacha(html: str) -> list[str]:
    problems = []
    if len(re.findall(r"<script", html, re.IGNORECASE)) != 1:
        problems.append("gacha.html: must contain exactly one <script")
    rest, count = _GACHA_SCRIPT.subn("", html)
    if count != 1:
        problems.append('gacha.html: expected <script> or <script type="module"> inline')
    for attr, value in _resource_values(rest):
        if not value.startswith(("data:", "#")):
            problems.append(f"gacha.html: {attr}= to {value!r}")
    for match in re.finditer(r'''url\(\s*["']?\s*([^)'\"]*)''', rest, re.IGNORECASE):
        value = match[1].strip()
        if not value.startswith(("data:", "#")):
            problems.append(f"gacha.html: CSS url() to {value!r}")
    return problems


def check_admin_web(root: Path, repo: Path | None = None) -> list[str]:
    """Return the failing freshness rules for the embedded admin web build."""
    if not root.is_dir():
        raise FileNotFoundError(root)

    app = root / "app"
    problems = []
    pin, pin_problem = _read_pin(root)
    info, info_problem = _read_build_info(app)
    if pin_problem:
        problems.append(f"rule 1: {pin_problem}")
    if info_problem:
        problems.append(f"rule 2: {info_problem}")
    if info is not None:
        if pin is not None and info["commit"] != pin:
            problems.append("rule 3: app/build-info.json commit differs from the SOURCE.md pin")
        if file_problems := _check_files(app, info["files"]):
            problems.append("rule 4: " + "; ".join(file_problems))

    pages, page_problems = _read_pages(app)
    if pin is not None:
        if meta_problems := page_problems + _check_meta(pages, pin):
            problems.append("rule 5: " + "; ".join(meta_problems))
        if repo is not None and (repo_problem := _check_repo(repo, pin)):
            if repo_problem.startswith("stale: "):
                problems.append(repo_problem)
            else:
                problems.append(f"rule 6: {repo_problem}")

    markup_problems = page_problems.copy()
    if "index.html" in pages:
        markup_problems.extend(_check_index(pages["index.html"]))
    if "gacha.html" in pages:
        markup_problems.extend(_check_gacha(pages["gacha.html"]))
    if markup_problems:
        problems.append("rule 7: " + "; ".join(markup_problems))
    return problems


def _main() -> int:
    parser = argparse.ArgumentParser(description="Check the embedded admin web build.")
    parser.add_argument("--root", type=Path, default=_DEFAULT_ROOT)
    parser.add_argument("--repo", type=Path)
    args = parser.parse_args()
    try:
        problems = check_admin_web(args.root, args.repo)
    except FileNotFoundError as error:
        parser.exit(2, f"{error}\n")
    for problem in problems:
        print(problem)
    if args.repo is None:
        print("repo not checked")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(_main())
