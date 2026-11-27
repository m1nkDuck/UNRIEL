"""Run from Unreal Editor with ExecutePythonScript or the Output Log."""

import json
from pathlib import Path
import sys
import traceback

import unreal as ue

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
STATUS = PROJECT / "Saved" / "DenDanLoiBuild.json"
MAP_FILE = PROJECT / "Content" / "Exploration" / "Maps" / "LangDauNguon.umap"


def status(phase, **details):
    STATUS.parent.mkdir(exist_ok=True)
    STATUS.write_text(json.dumps({"phase": phase, **details}, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    sys.path.insert(0, str(HERE))
    status("generating")
    try:
        for name in ("BlueprintGraphEditor", "PaperFlipbookFactory", "GeometryScript_NewAssetUtils"):
            if not hasattr(ue, name):
                raise RuntimeError(f"This Unreal Editor is missing {name}. Use Unreal Engine 5.8 or later with the project's editor plugins.")
        from exploration_sprites import build_sprite_assets
        from exploration_blueprints import build_blueprints
        from exploration_world import WorldBuilder

        world = WorldBuilder()
        map_exists = MAP_FILE.is_file()
        if not (map_exists and world.open_generated_map()):
            clips, keeper = build_sprite_assets(PROJECT)
            target_classes = build_blueprints(clips)
            world.build(target_classes, keeper, map_exists)
        if not MAP_FILE.is_file():
            raise RuntimeError(f"No saved map at {MAP_FILE}")
        status("ready", map=str(MAP_FILE))
        ue.log(f"Den Dan Loi content is ready: {MAP_FILE}")
    except Exception:
        error = traceback.format_exc()
        status("failed", error=error)
        ue.log_error(error)
        raise


if __name__ == "__main__":
    main()
