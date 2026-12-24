"""List every kind of registered content: its fields with their comments, who sets them and where they are called."""
import argparse
import ast
import inspect
from collections import defaultdict
from dataclasses import MISSING, fields
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def field_comments(kind):
    """{field: comment above it} of a kind, inherited fields included."""
    comments = {}
    for base in reversed(kind.__mro__[:-1]):
        lines, start = inspect.getsourcelines(base)
        for node in ast.parse(inspect.cleandoc("\n" + "".join(lines))).body[0].body:
            if not isinstance(node, ast.AnnAssign):
                continue
            above, line = [], node.lineno - 2
            while line >= 0 and lines[line].strip().startswith("#"):
                above.insert(0, lines[line].strip("# \n"))
                line -= 1
            beside = lines[node.end_lineno - 1].partition("  # ")[2].strip()
            comments[node.target.id] = " ".join(above) or beside
    return comments


def call_sites():
    """{field: files} of every REGISTRY.hooks("field") call in the package."""
    sites = defaultdict(list)
    for path in sorted(ROOT.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text("utf-8"))):
            if (
                isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "hooks"
                and node.args and isinstance(node.args[0], ast.Constant)
            ):
                sites[node.args[0].value].append(path.relative_to(ROOT).as_posix())
    return sites


def names(ids):
    """The ids in one line; a long list is cut short."""
    return ", ".join(ids) if len(ids) <= 20 else f"{', '.join(ids[:10])}, ... ({len(ids)} in all)"


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    from openbachelors import app, registry  # noqa: F401  (the app imports everything that registers)

    registry.check_registries()
    sites = call_sites()
    entries = defaultdict(list)
    for one in registry._registries:
        for entry in one:
            if entry not in entries[type(entry)]:
                entries[type(entry)].append(entry)
    for kind, members in sorted(entries.items(), key=lambda row: row[0].__qualname__):
        print(f"{kind.__qualname__}  ({kind.__module__}): {names([entry.id for entry in members])}")
        required = {field.name for field in fields(kind) if field.default is MISSING and field.default_factory is MISSING}
        for name, comment in field_comments(kind).items():
            if name in ("id", "keys"):
                continue
            print(f"  {name}: {comment}")
            if name in required:
                print("    required")
                continue
            users = [entry.id for entry in members if getattr(entry, name) is not None]
            print(f"    set by {names(users) or 'nobody'}; called in {', '.join(sites[name]) or 'no hooks() call, read from the entry'}")


if __name__ == "__main__":
    main()
