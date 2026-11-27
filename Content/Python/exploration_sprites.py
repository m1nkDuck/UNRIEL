"""Import the checked sprite atlas and save Paper 2D flipbooks."""

import json
from pathlib import Path

import unreal as ue

from exploration_world import ROOT


def build_sprite_assets(project):
    source = Path(project) / "Assets" / "Sprites"
    destination = f"{ROOT}/Sprites"
    tools = ue.AssetToolsHelpers.get_asset_tools()
    library = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
    paths = library.list_assets(destination, recursive=True) if library.does_directory_exist(destination) else []
    if not paths:
        task = ue.AssetImportTask()
        task.set_editor_property("filename", str(source / "Characters.paper2dsprites"))
        task.set_editor_property("destination_path", destination)
        task.set_editor_property("automated", True)
        task.set_editor_property("save", True)
        task.set_editor_property("factory", ue.PaperSpriteSheetImportFactory())
        tools.import_asset_tasks([task])
        paths = library.list_assets(destination, recursive=True)
    sprites = {}
    for asset_path in paths:
        item = ue.load_asset(asset_path)
        if isinstance(item, ue.PaperSprite):
            item.set_editor_property("pixels_per_unreal_unit", 0.35)
            source_uv = item.get_editor_property("source_uv")
            item.set_editor_property("pivot_mode", ue.SpritePivotMode.CUSTOM)
            item.set_editor_property("custom_pivot_point", ue.Vector2D(source_uv.x + 46, source_uv.y + 75))
            sprites[item.get_name().lower().removesuffix("_png")] = item
            library.save_loaded_asset(item)
        elif isinstance(item, ue.Texture2D):
            item.set_editor_property("filter", ue.TextureFilter.TF_NEAREST)
            item.set_editor_property("mip_gen_settings", ue.TextureMipGenSettings.TMGS_NO_MIPMAPS)
            library.save_loaded_asset(item)

    def frame_asset(name):
        sprite = sprites.get(name.lower())
        if sprite is None:
            raise RuntimeError(f"Atlas frame {name!r} was not imported. Available sprites: {sorted(sprites)}")
        return sprite

    flipbooks = {}
    for name, settings in json.loads((source / "clips.json").read_text(encoding="utf-8")).items():
        asset_name = f"FB_{name}"
        path = f"{destination}/{asset_name}"
        clip = ue.load_asset(path) if library.does_asset_exist(path) else None
        if clip is None:
            clip = tools.create_asset(asset_name, destination, ue.PaperFlipbook, ue.PaperFlipbookFactory())
        frames = []
        for frame in settings["frames"]:
            key_frame = ue.PaperFlipbookKeyFrame()
            key_frame.set_editor_property("sprite", frame_asset(frame))
            key_frame.set_editor_property("frame_run", 1)
            frames.append(key_frame)
        clip.set_editor_property("key_frames", frames)
        clip.set_editor_property("frames_per_second", settings["fps"])
        if not library.save_loaded_asset(clip):
            raise RuntimeError(f"Could not save {asset_name}")
        flipbooks[name] = clip
    return flipbooks, frame_asset("Keeper")
