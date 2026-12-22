"""Compare public official data with data/ at a game update; writes only with --write."""

import argparse
from pathlib import Path
import sys

from .official_data import context, events, operators, packs, sources


def _check(ctx):
    """Every subcommand for what is live or coming up; returns whether a source could not be read."""
    stories = events.side_stories(ctx)
    ctx.say(f"live or coming side stories: {', '.join(stories) or 'none'}")
    steps = [
        ("releases", lambda: operators.releases(ctx)),
        ("rosters", lambda: operators.rosters(ctx)),
        ("rate-ups", lambda: operators.rate_ups(ctx)),
        *((f"event-shop {activity}", lambda activity=activity: events.event_shop(ctx, activity))
          for activity in stories),
        *((f"trust-boost {activity}", lambda activity=activity: events.trust_boost(ctx, activity))
          for activity in stories),
        ("packs", lambda: packs.packs(ctx)),
    ]
    failed = False
    for name, step in steps:
        ctx.say(f"\n== {name}")
        try:
            step()
        except sources.SourceError as error:
            ctx.say(f"SOURCE ERROR: {error}")
            failed = True
    return failed


def _parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--cache", type=Path, help="response cache (default: tmp/official-data)")
    common.add_argument("--offline", action="store_true", help="read only the cache")
    common.add_argument("--accept-editing", action="store_true",
                        help="use a PRTS page tagged 编辑中 after you have checked it")
    common.add_argument("--data", type=Path, help="data folder to compare and write (default: data)")
    writing = argparse.ArgumentParser(add_help=False, parents=[common])
    writing.add_argument("--write", action="store_true", help="apply the diff and add provenance rows")
    replacing = argparse.ArgumentParser(add_help=False, parents=[writing])
    replacing.add_argument("--replace", action="store_true", help="also overwrite saved rows that differ")

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("releases", parents=[replacing], help="operator release times")
    commands.add_parser("rosters", parents=[writing], help="standard and Kernel rosters")
    rate_ups = commands.add_parser("rate-ups", parents=[writing], help="pool rate-ups")
    rate_ups.add_argument("pools", nargs="*", help="pool ids (default: every pool not ended yet)")
    for name, text in (("event-shop", "event shop shelf"), ("trust-boost", "event trust boost operators")):
        command = commands.add_parser(name, parents=[replacing], help=text)
        command.add_argument("activity", help="activity id, e.g. act47sre")
        command.add_argument("--page", help="PRTS page title, when the name does not find it")
    bundles = commands.add_parser("packs", parents=[writing], help="one-time cash packs")
    bundles.add_argument("goods", nargs="*", help="good ids (default: current and announced ones)")
    bundles.add_argument("--text", type=Path, action="append", default=[],
                         help="a saved announcement text, when the game no longer lists it")
    commands.add_parser("check", parents=[common], help="dry run of everything live or coming up")
    return parser


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    args = _parser().parse_args()
    # Importing openbachelors already needs the tree root as the working directory.
    root = Path.cwd()
    reader = sources.Sources(args.cache or root / "tmp" / "official-data", args.offline)
    ctx = context.Context(
        root, args.data or root / "data", reader, write=getattr(args, "write", False),
        replace=getattr(args, "replace", False), accept_editing=args.accept_editing,
    )
    failed = False
    try:
        if args.command == "releases":
            operators.releases(ctx)
        elif args.command == "rosters":
            operators.rosters(ctx)
        elif args.command == "rate-ups":
            operators.rate_ups(ctx, args.pools)
        elif args.command == "event-shop":
            events.event_shop(ctx, args.activity, args.page)
        elif args.command == "trust-boost":
            events.trust_boost(ctx, args.activity, args.page)
        elif args.command == "packs":
            packs.packs(ctx, args.goods, args.text)
        else:
            failed = _check(ctx)
        ctx.say("")
        code = ctx.finish()
    except (context.BadInput, sources.SourceError) as error:
        print(f"import_official_data: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"import_official_data: cannot write: {error}", file=sys.stderr)
        return 2
    if args.command == "check":
        print(f"\n{len(ctx.problems)} item(s) need a human, {ctx.changes} data file(s) have changes to import")
        for problem in ctx.problems:
            print(f"- {problem}")
        code = 1 if ctx.problems or ctx.changes else 0
    return 2 if failed else code


if __name__ == "__main__":
    sys.exit(main())
