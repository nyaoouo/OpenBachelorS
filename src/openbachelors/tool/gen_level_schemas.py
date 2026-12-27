"""Generate resource/level_schemas.py from OpenArknightsFBS level schema revisions."""

import argparse
from pathlib import Path
import re
import subprocess
import sys

REVISIONS = ("0cc417e", "3cd8398", "7179e14", "b11b249", "6121fa9", "fdeb291", "b24069f", "f05471a")
REPOSITORY = "https://github.com/MooncellWiki/OpenArknightsFBS"
SCHEMA_PATH = "FBS/prts___levels.fbs"
OUTPUT = Path(__file__).resolve().parent.parent / "resource" / "level_schemas.py"
WRAPPED_TABLE = "clz_Torappu_EnemyDatabase_AttributesData"
SCALARS = {
    "bool": (1, 0, 1), "byte": (1, -128, 127), "ubyte": (1, 0, 255), "short": (2, -(1 << 15), (1 << 15) - 1),
    "ushort": (2, 0, (1 << 16) - 1), "int": (4, -(1 << 31), (1 << 31) - 1), "uint": (4, 0, (1 << 32) - 1),
    "long": (8, -(1 << 63), (1 << 63) - 1), "ulong": (8, 0, (1 << 64) - 1), "float": (4, 0, 0), "double": (8, 0, 0),
}
INTEGERS = ("byte", "ubyte", "short", "ushort", "int", "uint", "long", "ulong")
COMMENT = re.compile(r"//[^\n]*")
DECLARATION = re.compile(r"^(\w+)[ \t]+(\w+)[ \t]*(?::[ \t]*(\w+))?[ \t]*\{(.*?)\}[ \t]*$", re.S | re.M)
FIELD = re.compile(r"^(\w+)\s*:\s*(\[\s*\w+\s*\]|\w+)\s*(?:\(\s*(\w*)\s*\))?$")
ROOT = re.compile(r"^root_type\s+(\w+)\s*;\s*$")
WIDTH = 118


class SchemaError(Exception):
    pass


def parse(text, revision, *, unique_enum_shorts=True):
    """Parse one schema text into (root table, tables, enums)."""
    text = COMMENT.sub("", text)
    tables, enums, roots = {}, {}, []
    for kind, name, base, body in DECLARATION.findall(text):
        if kind == "table":
            if base:
                raise SchemaError(f"{revision}: table {name} has a base type")
            fields = []
            for statement in body.split(";"):
                statement = statement.strip()
                if not statement:
                    continue
                if "=" in statement:
                    raise SchemaError(f"{revision}: {name} has a field default: {statement}")
                match = FIELD.match(statement)
                if match is None:
                    raise SchemaError(f"{revision}: {name} has an unsupported field: {statement}")
                if match[3] not in (None, "", "key"):
                    raise SchemaError(f"{revision}: {name} has an unsupported attribute: {statement}")
                if any(match[1] == old for old, _ in fields):
                    raise SchemaError(f"{revision}: {name} has a duplicate field: {statement}")
                fields.append((match[1], re.sub(r"\s+", "", match[2])))
            if name in tables:
                raise SchemaError(f"{revision}: duplicate table {name}")
            tables[name] = tuple(fields)
        elif kind == "enum":
            if base not in INTEGERS:
                raise SchemaError(f"{revision}: enum {name} has base type {base!r}")
            members, value = [], -1
            for statement in body.split(","):
                statement = statement.strip()
                if not statement:
                    continue
                member, equals, number = (part.strip() for part in statement.partition("="))
                if equals and not re.fullmatch(r"[+-]?(?:0[xX][0-9a-fA-F]+|0|[1-9][0-9]*)", number):
                    raise SchemaError(f"{revision}: enum {name} has a bad member: {statement}")
                value = int(number, 0) if equals else value + 1
                if not re.fullmatch(r"\w+", member) or any(member == old for old, _ in members):
                    raise SchemaError(f"{revision}: enum {name} has a bad member: {statement}")
                members.append((member, value))
            if name in enums:
                raise SchemaError(f"{revision}: duplicate enum {name}")
            enums[name] = (base, tuple(members))
        else:
            raise SchemaError(f"{revision}: unsupported {kind} {name}")
    rest = DECLARATION.sub("", text)
    for statement in (line.strip() for line in rest.splitlines()):
        if not statement:
            continue
        match = ROOT.match(statement)
        if match is None:
            raise SchemaError(f"{revision}: unsupported statement: {statement}")
        roots.append(match[1])
    if len(roots) != 1 or roots[0] not in tables:
        raise SchemaError(f"{revision}: root_type must name exactly one table")
    check(revision, tables, enums, unique_enum_shorts)
    return roots[0], tables, enums


def short_name(name):
    return name.rsplit("_", 1)[-1]


def check(revision, tables, enums, unique_enum_shorts=True):
    shorts = {}
    for name in enums:
        if unique_enum_shorts and shorts.setdefault(short_name(name), name) != name:
            raise SchemaError(f"{revision}: enums {shorts[short_name(name)]} and {name} share a short name")
        if name in tables:
            raise SchemaError(f"{revision}: {name} is both a table and an enum")
    for name, fields in tables.items():
        for field, kind in fields:
            element = kind[1:-1] if kind.startswith("[") else kind
            if element not in SCALARS and element != "string" and element not in tables and element not in enums:
                raise SchemaError(f"{revision}: {name}.{field} has an unknown type {kind}")
    for field, kind in tables.get(WRAPPED_TABLE, ()):
        wrapper = dict(tables.get(kind, ()))
        value = wrapper.get("m_value")
        if kind not in tables or wrapper.get("m_defined") != "bool" or value is None:
            raise SchemaError(f"{revision}: {WRAPPED_TABLE}.{field} is not a defined/value wrapper")
        if value not in SCALARS and (value not in enums or value.startswith("[")):
            raise SchemaError(f"{revision}: {WRAPPED_TABLE}.{field} wraps a non-numeric value {value}")


def git_text(checkout, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "-C", str(checkout), *args], stderr=subprocess.PIPE)


def load(checkout):
    commits, parsed = {}, {}
    for revision in REVISIONS:
        commit = git_text(checkout, "rev-parse", "--verify", f"{revision}^{{commit}}").decode().strip()
        if not commit.startswith(revision):
            raise SchemaError(f"{revision}: resolves to {commit}")
        commits[revision] = commit
        text = git_text(checkout, "show", f"{revision}:{SCHEMA_PATH}").decode("utf-8")
        parsed[revision] = parse(text, revision)
    return commits, parsed


def wrapped(items, indent):
    lines, line = [], ""
    for item in items:
        if line and len(indent) + len(line) + 1 + len(item) > WIDTH:
            lines.append(indent + line)
            line = ""
        line = f"{line} {item}" if line else item
    if line:
        lines.append(indent + line)
    return "\n".join(lines)


def render(commits, parsed):
    tables, enums, layouts = {}, {}, {}
    for revision in REVISIONS:
        root, revision_tables, revision_enums = parsed[revision]
        table_index, enum_index = {}, {}
        for name, fields in revision_tables.items():
            variants = tables.setdefault(name, [])
            if fields not in variants:
                variants.append(fields)
            table_index[name] = variants.index(fields)
        for name, enum in revision_enums.items():
            variants = enums.setdefault(name, [])
            if enum not in variants:
                variants.append(enum)
            enum_index[name] = variants.index(enum)
        layouts[revision] = (root, table_index, enum_index)
    out = [
        '"""Level data layouts of the vendored LevelData schema revisions. Generated; never edit by hand.',
        "",
        f"Derived from {SCHEMA_PATH} of OpenArknightsFBS ({REPOSITORY}),",
        "at these commits:",
        *(f"  {revision}  {commits[revision]}" for revision in REVISIONS),
        "That repository carries no licence file (its README has no licence section); the layouts are vendored",
        "with attribution, and the licence question is recorded, not resolved.",
        "Regenerate: PYTHONPATH=src python -B -m openbachelors.tool.gen_level_schemas",
        "  --fbs <OpenArknightsFBS checkout>",
        '"""',
        "",
        "REVISIONS = (" + ", ".join(f'"{revision}"' for revision in REVISIONS) + ")",
        "SOURCE = {",
        f'    "repository": "{REPOSITORY}",',
        f'    "path": "{SCHEMA_PATH}",',
        '    "commits": {',
        *(f'        "{revision}": "{commits[revision]}",' for revision in REVISIONS),
        "    },",
        "}",
        "",
        "# table name -> distinct ordered ((field, type), ...) layouts;",
        "# a type is a scalar, string, table or enum name, or [type]",
        "TABLES = {",
    ]
    for name, variants in tables.items():
        out.append(f'    "{name}": (')
        for fields in variants:
            out.append("        (")
            out.append(wrapped([f'("{field}", "{kind}"),' for field, kind in fields], "            "))
            out.append("        ),")
        out.append("    ),")
    out.append("}")
    out.append("")
    out.append("# enum name -> distinct (base type, ((member, value), ...)) layouts")
    out.append("ENUMS = {")
    for name, variants in enums.items():
        out.append(f'    "{name}": (')
        for base, members in variants:
            out.append(f'        ("{base}", (')
            out.append(wrapped([f'("{member}", {value}),' for member, value in members], "            "))
            out.append("        )),")
        out.append("    ),")
    out.append("}")
    out.append("")
    out.append("# revision -> (root table, {table name: TABLES variant}, {enum name: ENUMS variant})")
    out.append("LAYOUTS = {")
    for revision, (root, table_index, enum_index) in layouts.items():
        out.append(f'    "{revision}": (')
        out.append(f'        "{root}",')
        out.append("        {")
        out.append(wrapped([f'"{name}": {index},' for name, index in table_index.items()], "            "))
        out.append("        },")
        out.append("        {")
        out.append(wrapped([f'"{name}": {index},' for name, index in enum_index.items()], "            "))
        out.append("        },")
        out.append("    ),")
    out.append("}")
    return ("\n".join(out) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fbs", type=Path, required=True, help="OpenArknightsFBS git checkout")
    parser.add_argument("--out", type=Path, default=OUTPUT, help="module to write, or to compare with --check")
    parser.add_argument("--check", action="store_true", help="exit 0 when --out equals the regenerated module, else 1")
    args = parser.parse_args()
    try:
        data = render(*load(args.fbs))
        current = args.out.read_bytes() if args.check else None
    except (OSError, subprocess.CalledProcessError, UnicodeDecodeError, SchemaError) as error:
        detail = error
        if isinstance(error, subprocess.CalledProcessError):
            detail = error.stderr.decode(errors="replace").strip() or error
        print(f"gen_level_schemas: {detail}", file=sys.stderr)
        return 2
    if args.check:
        if current != data:
            print(f"gen_level_schemas: {args.out} differs from the regenerated module", file=sys.stderr)
            return 1
        print(f"{args.out} is current")
        return 0
    args.out.write_bytes(data)
    print(f"wrote {args.out} ({len(data)} bytes, {len(REVISIONS)} revisions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
