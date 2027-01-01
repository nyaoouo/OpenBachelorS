"""Write data/rlv2_archive_media.json: where a run hears the music of the archive, and its pictures without a scene.

--gamedata: a directory of decoded official tables and levels of the same version, with excel/ and levels/.
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path


TARGET = Path(__file__).resolve().parents[3] / "data/rlv2_archive_media.json"
BATTLES, MAPS = "battle.", "sys."
# Pictures of the ending stories, by the ending icons of the exhibition pages on PRTS.
ENDED = {
    "ro2_ending_3": ["pic_rogue_2_51"], "ro3_ending_3": ["pic_rogue_3_34"], "ro4_ending_3": ["pic_rogue_4_44"],
    "ro4_ending_5": ["pic_rogue_4_53"], "ro5_ending_3": ["pic_rogue_5_49"], "ro5_ending_4": ["pic_rogue_5_59"],
    "ro6_ending_2": ["pic_rogue_6_40"], "ro6_ending_3": ["pic_rogue_6_44"],
    # LOCAL: the sources do not say where these show; a track without a place opens with the first ending.
    "ro6_ending_4": ["pic_rogue_6_49"], "ro2_ending_1": ["music_rogue_2_12"],
}
LOCAL_HEARD = {"rogue_6": {"ON_ROGUELIKE_MAPSECRET": ["pic_rogue_6_26"]}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gamedata", type=Path, required=True)
    root = parser.parse_args().gamedata

    def read(path):
        return json.loads((root / path).read_text(encoding="utf-8"))

    themes = read("excel/roguelike_topic_table.json")["details"]
    tracks = [row for row in read("excel/audio_data.json")["musics"] if row["id"].startswith("music_rogue_")]
    heard, fought = defaultdict(dict, LOCAL_HEARD), {}
    for theme_id, theme in themes.items():
        levels = {
            stage_id: (root / f"levels/{stage['levelId'].lower()}.json").read_text(encoding="utf-8")
            for stage_id, stage in theme["stages"].items() if stage["levelId"]
        }
        for track in tracks:
            if not track["id"].startswith(f"music_{theme_id}_"):
                continue
            place, signal = track["bank"].split(".", 1)
            if f"{place}." == BATTLES:
                # Named as the music of the level or by a trigger within it.
                event = re.compile(rf"\b{signal.rsplit('.', 1)[1]}\b")
                fought[track["id"]] = sorted(stage_id for stage_id, level in levels.items() if event.search(level))
            elif f"{place}." == MAPS:
                name, _, variant = signal.partition(f".{theme_id}")
                heard[theme_id].setdefault(name + variant, []).append(track["id"])
    TARGET.write_text(json.dumps({
        "source": "official: audio_data musics, bgmEvent and triggers of the levels; prts: pictures of ending stories",
        "heard": heard, "fought": fought, "ended": ENDED,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
