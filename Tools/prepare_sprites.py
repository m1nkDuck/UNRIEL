"""Pack PixelLab preview frames into a transparent Paper 2D atlas."""

import json
from pathlib import Path

from PIL import Image

PROJECT = Path(__file__).resolve().parent.parent
INPUT = PROJECT / "Assets" / "PixelLab"
OUTPUT = PROJECT / "Assets" / "Sprites"
PREVIEW_BACKGROUND = (31, 37, 44, 255)
SIZE = 92
LABEL = 18
STRIDE = SIZE + LABEL
PADDING = 2
CELL = SIZE + 2 * PADDING
BASELINE = 75
DIRECTIONS = ("north", "south", "west", "east")
DIAGONALS = ("northeast", "northwest", "southeast", "southwest")


def extract_frame(filename, index=0):
    with Image.open(INPUT / f"{filename}.png") as source:
        x = index % 3 * SIZE
        y = index // 3 * STRIDE + LABEL
        frame = source.crop((x, y, x + SIZE, y + SIZE)).convert("RGBA")
    # Workbench previews put an opaque background and a label around each frame.
    pixels = frame.load()
    for y in range(SIZE):
        for x in range(SIZE):
            if pixels[x, y] == PREVIEW_BACKGROUND:
                pixels[x, y] = (0, 0, 0, 0)
    bounds = frame.getbbox()
    if bounds is None or bounds[0] <= 1 or bounds[1] <= 1 or bounds[2] >= 91 or bounds[3] >= 91:
        raise ValueError(f"Missing or clipped artwork in {filename} frame {index + 1}: {bounds}")
    return frame


def register(frame, dx, dy):
    output = Image.new("RGBA", (SIZE, SIZE))
    bounds = frame.getbbox()
    if not (0 <= bounds[0] + dx < bounds[2] + dx <= SIZE and 0 <= bounds[1] + dy < bounds[3] + dy <= SIZE):
        raise ValueError(f"Registration would clip {bounds} with offset {(dx, dy)}")
    output.paste(frame, (dx, dy))
    return output


def build_frames(directions):
    frames, clips = {}, {}
    for direction in directions:
        idle = f"Idle_{direction}"
        standing = extract_frame(idle)
        left, _, right, bottom = standing.getbbox()
        dx, dy = SIZE // 2 - (left + right) // 2, BASELINE - bottom
        frames[idle] = register(standing, dx, dy)
        clips[idle] = {"fps": 10, "frames": [idle]}
        walk = f"Walk_{direction}"
        # Template frames 6 and 7 of south were generated facing away.
        accepted = (0, 1, 2, 3, 4, 7) if direction == "south" else range(8)
        frame_names = []
        for frame_num, original_index in enumerate(accepted, 1):
            name = f"{walk}_{frame_num:02d}"
            frames[name] = register(extract_frame(walk, original_index), dx, dy)
            frame_names.append(name)
        clips[walk] = {"fps": 10, "frames": frame_names}
    return frames, clips


def write_atlas(atlas_name, frames):
    atlas = Image.new("RGBA", (1024, 512))
    sheet_frames = {}
    for index, (name, frame) in enumerate(frames.items()):
        x, y = index % 10 * CELL + PADDING, index // 10 * CELL + PADDING
        atlas.paste(frame, (x, y))
        sheet_frames[name + ".png"] = {
            "frame": {"x": x, "y": y, "w": SIZE, "h": SIZE},
            "rotated": False, "trimmed": False,
            "spriteSourceSize": {"x": 0, "y": 0, "w": SIZE, "h": SIZE},
            "sourceSize": {"w": SIZE, "h": SIZE},
            "pivot": {"x": 0.5, "y": BASELINE / SIZE},
        }
    atlas.save(OUTPUT / f"{atlas_name}.png")
    with (OUTPUT / f"{atlas_name}.paper2dsprites").open("w", encoding="utf-8") as file:
        json.dump({"frames": sheet_frames, "meta": {
            "app": "http://www.codeandweb.com/texturepacker", "version": "1.0",
            "image": f"{atlas_name}.png", "format": "RGBA8888", "size": {"w": 1024, "h": 512}, "scale": "1",
        }}, file, indent=2)


def main():
    frames, clips = build_frames(DIRECTIONS)
    keeper = extract_frame("Keeper")
    left, _, right, bottom = keeper.getbbox()
    frames["Keeper"] = register(keeper, SIZE // 2 - (left + right) // 2, BASELINE - bottom)
    diagonal_frames, diagonal_clips = build_frames(DIAGONALS)
    clips.update(diagonal_clips)
    OUTPUT.mkdir(exist_ok=True)
    write_atlas("Characters", frames)
    write_atlas("CharactersDiagonals", diagonal_frames)
    (OUTPUT / "clips.json").write_text(json.dumps(clips, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared {len(frames) + len(diagonal_frames)} frames and {len(clips)} flipbooks.")


if __name__ == "__main__":
    main()
