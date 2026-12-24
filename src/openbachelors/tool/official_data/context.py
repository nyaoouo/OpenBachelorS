"""One run's tables, data files, provenance rows and findings."""

import json
import re
import time
from pathlib import PurePosixPath

from ...const import filepath
from .jsontext import Document


RELEASES = "opening_stage_cutoff_releases.json"
GACHA = "gacha_data.json"
SUPPLEMENTS = "gacha_opening_supplements.json"
SIDE_STORIES = "side_story/"
BUNDLES = "opening_shop_bundles.json"


class BadInput(Exception):
    pass


def event_file(activity_id):
    """The file of one side story, below data/; the only kind of data file the tool creates."""
    return f"{SIDE_STORIES}{activity_id}.json"


class Context:
    def __init__(self, root, data_dir, sources, write=False, replace=False, accept_editing=False):
        self.root = root
        self.data_dir = data_dir
        self.sources = sources
        self.write = write
        self.replace = replace
        self.accept_editing = accept_editing
        self.now = int(time.time())
        self.problems = []
        self.changes = 0
        self._tables = {}
        self._documents = {}
        self._provenance = {}
        self._operators = None
        self._obtain = None

    def say(self, message):
        print(message)

    def problem(self, message):
        """Something a human has to look at; whatever it names is not written."""
        print(f"NEEDS A HUMAN: {message}")
        if message not in self.problems:
            self.problems.append(message)

    def table(self, relative):
        if relative not in self._tables:
            try:
                self._tables[relative] = json.loads((self.root / relative).read_text(encoding="utf-8"))
            except (OSError, ValueError) as error:
                raise BadInput(f"cannot read {relative}: {error}") from None
        return self._tables[relative]

    def characters(self):
        return self.table(filepath.CHARACTER_TABLE)

    def operators(self):
        """{name: [charId]} of the obtainable operators."""
        if self._operators is None:
            self._operators = {}
            for char_id, row in self.characters().items():
                if (
                    char_id.startswith("char_") and not row["isNotObtainable"]
                    and row["profession"] not in ("TOKEN", "TRAP")
                ):
                    self._operators.setdefault(row["name"], []).append(char_id)
        return self._operators

    def name_of(self, char_id):
        row = self.characters().get(char_id)
        return row["name"] if row else char_id

    def document(self, name, provenance=False):
        # A sidecar is named after its data file alone, also for files in folders.
        key = f"provenance/{PurePosixPath(name).name}" if provenance else name
        if key not in self._documents:
            empty = ("[]\n" if provenance else "{}\n") if name.startswith(SIDE_STORIES) else None
            try:
                self._documents[key] = Document(self.data_dir / key, empty)
            except (OSError, ValueError) as error:
                raise BadInput(f"cannot read {self.data_dir / key}: {error}") from None
        return self._documents[key]

    def obtain_rows(self):
        """(rows {charId, onlineTime, method}, query URL, date) of the PRTS operator acquisition table."""
        if self._obtain is None:
            self._obtain = self.sources.cargo(
                tables="char_obtain,chara",
                join_on="char_obtain._pageName=chara._pageName",
                fields="chara.charId=charId,char_obtain.cnOnlineTime=onlineTime,char_obtain.obtainMethod=method",
                order_by="chara.charId",
            )
            rows = self._obtain[0]
            if not rows or any(not {"charId", "onlineTime", "method"} <= row.keys() for row in rows):
                raise BadInput("the PRTS cargo query returned an unexpected shape")
        return self._obtain

    def record(self, name, target, kind, source, fetched, replaces=False):
        """Queue a provenance row for data/provenance/<name>; `replaces` drops the rows the target had."""
        row = {"target": target, "class": kind, "source": source, "recorded": fetched}
        self._provenance.setdefault(name, []).append((row, replaces))

    def shift_provenance(self, name, list_path, removed):
        """Keep index targets under `list_path` true after member `removed` left the list."""
        document = self.document(name, provenance=True)
        pattern = re.compile(re.escape(list_path) + r"/(\d+)(/.*)?$")
        for position, row in reversed(list(enumerate(document.data))):
            match = pattern.match(row["target"])
            if match is None or int(match[1]) < removed:
                continue
            if int(match[1]) == removed:
                document.delete([], position)
            else:
                document.replace([position, "target"], f"{list_path}/{int(match[1]) - 1}{match[2] or ''}")

    def _apply_provenance(self):
        for name, queued in self._provenance.items():
            document = self.document(name, provenance=True)
            replaced = [row["target"] for row, replaces in queued if replaces]
            if replaced:
                for position, row in reversed(list(enumerate(document.data))):
                    target = row["target"]
                    if any(target == old or target.startswith(old + "/") for old in replaced):
                        document.delete([], position)
            rows = [row for row, _ in queued]
            if document.data:
                document.append([], rows)
            else:
                document.fill_lines(rows)

    def finish(self):
        """Print the diff of every changed data file and, with --write, save it with its provenance rows."""
        changed = [key for key, document in self._documents.items()
                   if document.changed and not key.startswith("provenance/")]
        for key in changed:
            self.say(self._documents[key].diff(f"data/{key}"))
        self.changes = len(changed)
        rows = sum(len(queued) for queued in self._provenance.values())
        if not changed:
            self.say("no data change")
        elif not self.write:
            self.say(f"dry run: {len(changed)} file(s) would change, with {rows} provenance row(s); "
                     "run again with --write")
        else:
            self._apply_provenance()
            saved = [key for key, document in self._documents.items() if document.changed]
            for key in saved:
                self._documents[key].save()
            self.say(f"wrote {', '.join('data/' + key for key in saved)} ({rows} provenance row(s))")
        return 1 if self.problems else 0
