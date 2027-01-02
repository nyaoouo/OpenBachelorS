"""Generate client table layouts from OpenArknightsFBS schema revisions."""

import argparse
from pathlib import Path
import subprocess
import sys

from .gen_level_schemas import REPOSITORY, SchemaError, git_text, parse, wrapped

REVISIONS = ("f05471a",)
TABLE_FILES = {
    "retro": "FBS/retro_table.fbs",
    "medal": "FBS/medal_table.fbs",
    "item": "FBS/item_table.fbs",
    "campaign": "FBS/campaign_table.fbs",
}
OUTPUT = Path(__file__).resolve().parent.parent / "resource" / "table_schemas.py"
GARRISON_FILES = {name: f"FBS/{name}_table.fbs" for name in ("activity", "stage", "zone", "arkvent")}
OPERATOR_FILES = {
    name: f"FBS/{name}_table.fbs" for name in ("character", "skill", "skin", "handbook_info", "charword")
}
ROGUELIKE_FILES = {"roguelike_topic": "FBS/roguelike_topic_table.fbs", "audio": "FBS/audio_data.fbs"}
SANDBOX_FILES = {"sandbox_perm": "FBS/sandbox_perm_table.fbs"}
STORY_REVIEW_FILES = {"story_review": "FBS/story_review_table.fbs"}
SWITCHES = {
    "garrison": GARRISON_FILES, "operator": OPERATOR_FILES, "roguelike": ROGUELIKE_FILES, "sandbox": SANDBOX_FILES,
    "story-review": STORY_REVIEW_FILES,
}


def require_zero_defaults(label, tables, enums):
    """The codec omits all-zero scalars, which is right only while every scalar default is 0 (no `= x` defaults)."""
    for name, fields in tables.items():
        for field, kind in fields:
            if kind in enums and all(value != 0 for _, value in enums[kind][1]):
                raise SchemaError(f"{label}: {name}.{field} is enum {kind} without a zero member")


def load(checkout, files=TABLE_FILES):
    commits, parsed = {}, {}
    for revision in REVISIONS:
        commit = git_text(checkout, "rev-parse", "--verify", f"{revision}^{{commit}}").decode().strip()
        if not commit.startswith(revision):
            raise SchemaError(f"{revision}: resolves to {commit}")
        commits[revision] = commit
        for logical, path in files.items():
            text = git_text(checkout, "show", f"{revision}:{path}").decode("utf-8")
            parsed[revision, logical] = parse(text, f"{revision}:{logical}", unique_enum_shorts=False)
            require_zero_defaults(f"{revision}:{logical}", *parsed[revision, logical][1:])
    return commits, parsed


def render(commits, parsed, files=TABLE_FILES):
    tables, enums, layouts = {}, {}, {}
    for revision in REVISIONS:
        layouts[revision] = {}
        for logical in files:
            root, revision_tables, revision_enums = parsed[revision, logical]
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
            layouts[revision][logical] = (root, table_index, enum_index)
    *others, last = files
    names = f"{', '.join(others)} and {last}" if others else last
    switch = next((f" --{name}" for name, chosen in SWITCHES.items() if files == chosen), "")
    out = [
        f'"""Client table layouts of the vendored {names} table schema revisions. Generated; never edit.',
        "",
        "Derived from " + ", ".join(files.values()) + " of",
        "OpenArknightsFBS (" + REPOSITORY + "), at these commits:",
        *(f"  {revision}  {commits[revision]}" for revision in REVISIONS),
        "That repository carries no licence file (its README has no licence section); the layouts are vendored",
        "with attribution, and the licence question is recorded, not resolved.",
        "Regenerate: PYTHONPATH=src python -B -m openbachelors.tool.gen_table_schemas",
        "  --fbs <OpenArknightsFBS checkout>" + switch,
        '"""',
        "",
        "REVISIONS = (" + " ".join(f'"{revision}",' for revision in REVISIONS) + ")",
        "SOURCE = {",
        f'    "repository": "{REPOSITORY}",',
        '    "paths": {',
        *(f'        "{logical}": "{path}",' for logical, path in files.items()),
        "    },",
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
    out.append("# revision -> logical table -> (root table, {table name: TABLES variant}, {enum name: ENUMS variant})")
    out.append("LAYOUTS = {")
    for revision, logicals in layouts.items():
        out.append(f'    "{revision}": {{')
        for logical, (root, table_index, enum_index) in logicals.items():
            out.append(f'        "{logical}": (')
            out.append(f'            "{root}",')
            out.append("            {")
            out.append(wrapped([f'"{name}": {index},' for name, index in table_index.items()], "                "))
            out.append("            },")
            out.append("            {")
            out.append(wrapped([f'"{name}": {index},' for name, index in enum_index.items()], "                "))
            out.append("            },")
            out.append("        ),")
        out.append("    },")
    out.append("}")
    return ("\n".join(out) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fbs", type=Path, required=True, help="OpenArknightsFBS git checkout")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--garrison", action="store_true", help="generate the separate event table layouts")
    group.add_argument("--operator", action="store_true", help="generate the local operator table layouts")
    group.add_argument("--sandbox", action="store_true", help="generate the layout of the 生息演算 table")
    group.add_argument("--roguelike", action="store_true", help="generate the topic and sound table layouts of Integrated Strategies")
    group.add_argument("--story-review", action="store_true", help="generate the layout of the story archive table")
    parser.add_argument("--out", type=Path, help="module to write, or to compare with --check")
    parser.add_argument("--check", action="store_true", help="exit 0 when --out equals the regenerated module, else 1")
    args = parser.parse_args()
    files, output = TABLE_FILES, OUTPUT
    if args.garrison:
        files, output = GARRISON_FILES, OUTPUT.with_name("garrison_schemas.py")
    elif args.operator:
        files, output = OPERATOR_FILES, OUTPUT.with_name("operator_schemas.py")
    elif args.sandbox:
        files, output = SANDBOX_FILES, OUTPUT.with_name("sandbox_schemas.py")
    elif args.roguelike:
        files, output = ROGUELIKE_FILES, OUTPUT.with_name("roguelike_schemas.py")
    elif args.story_review:
        files, output = STORY_REVIEW_FILES, OUTPUT.with_name("story_review_schemas.py")
    if args.out is None:
        args.out = output
    try:
        data = render(*load(args.fbs, files), files)
        current = args.out.read_bytes() if args.check else None
    except (OSError, subprocess.CalledProcessError, UnicodeDecodeError, SchemaError) as error:
        detail = error
        if isinstance(error, subprocess.CalledProcessError):
            detail = error.stderr.decode(errors="replace").strip() or error
        print(f"gen_table_schemas: {detail}", file=sys.stderr)
        return 2
    if args.check:
        if current != data:
            print(f"gen_table_schemas: {args.out} differs from the regenerated module", file=sys.stderr)
            return 1
        print(f"{args.out} is current")
        return 0
    args.out.write_bytes(data)
    print(f"wrote {args.out} ({len(data)} bytes, {len(REVISIONS)} revisions)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
