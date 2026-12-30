from functools import cache
from hashlib import sha256
import json
import logging
import os
from pathlib import Path

from .. import features
from . import runtime_assets
from ..util import startup_progress
from ..util.const_json_loader import const_json_loader


GENERATOR_TABLES: tuple[str, ...] = (
    "activity_table.json", "campaign_table.json", "char_patch_table.json", "character_table.json", "crisis_v2_table.json",
    "gacha_table.json", "gamedata_const.json", "roguelike_topic_table.json", "shop_client_table.json",
    "handbook_info_table.json", "skill_table.json", "skin_table.json", "special_operator_table.json", "charword_table.json",
    "stage_table.json", "uniequip_table.json",
    "zone_table.json", *(table for feature in features.FEATURES for table in feature.generator_tables),
)
logger = logging.getLogger(__name__)
_PACKAGE_KEY = "openbachelors/"
_CATALOG = "side_story_resources/catalog.json"
_RELEASE_KEY = "release/assets-release.json"


def _digest(path):
    digest = sha256()
    with path.open("rb") as stream:
        while block := stream.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def _sources():
    package = Path(__file__).resolve().parents[1]
    files = {}
    for directory, names, filenames in os.walk(package, onerror=_raise):
        names[:] = [name for name in names if name != "__pycache__"]
        for filename in filenames:
            path = Path(directory, filename)
            if path.suffix == ".py" and path.is_file():
                files[_PACKAGE_KEY + path.relative_to(package).as_posix()] = path
    data = Path("data")
    if data.is_dir():
        for directory, _, filenames in os.walk(data, onerror=_raise):
            for filename in filenames:
                path = Path(directory, filename)
                relative = path.relative_to(data).as_posix()
                # Operator folders count only while switched on, see with_operators.
                if (path.is_file() and not relative.startswith("custom_operators/")
                        and (not relative.startswith("side_story_resources/") or relative == _CATALOG)):
                    files["data/" + relative] = path
    for name in GENERATOR_TABLES:
        files["res/excel/" + name] = Path("res/excel", name)
    if (release := runtime_assets.active_roots().release) is not None:
        files[_RELEASE_KEY] = release / "assets-release.json"
    return files


def _raise(error):
    raise error


def _installed_inputs():
    # The launcher links src, data and res to one immutable release, but copies conf.
    release = runtime_assets.active_roots().release
    source = Path(__file__).resolve().parents[3]
    if release is None or not (source / "obs-release.json").is_file():
        return None
    version, files = runtime_assets.release_manifest(release)
    config = [[path.as_posix(), _digest(path)] for path in sorted(Path("conf").rglob("*.json"))]
    return ["obs-installed-generator/1", str(source), version, sorted(files.items()), config]


@cache
def generator_fingerprint() -> str | None:
    try:
        installed = _installed_inputs()
        if installed is not None:
            return sha256(json.dumps(installed, separators=(",", ":")).encode()).hexdigest()
        entries = []
        for key, path in sorted(_sources().items()):
            try:
                entries.append([key, _digest(path)])
            except FileNotFoundError:
                if not key.startswith(("res/excel/", "release/")):
                    raise
                entries.append([key, None])
            startup_progress.tick()
    except (OSError, ValueError) as error:
        logger.warning("Cannot fingerprint the resource generator inputs (%s): %s", getattr(error, "filename", None) or "asset roots", error)
        return None
    document = ["obs-generator-fingerprint/1", entries]
    return sha256(json.dumps(document, separators=(",", ":")).encode()).hexdigest()


def with_operators(fingerprint, settings):
    """The fingerprint of a build under these settings, which also reads the local operators switched on."""
    on = const_json_loader.local_operator.on(settings)
    if fingerprint is None or not on:
        return fingerprint
    document = [fingerprint, sorted((key, operator.digest) for key, operator in on.items())]
    return sha256(json.dumps(document, separators=(",", ":")).encode()).hexdigest()
