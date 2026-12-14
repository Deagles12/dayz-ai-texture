"""Make original geometry and a reference without loading ComfyUI or model weights."""
from pathlib import Path
import sys

from PIL import Image, ImageDraw
import trimesh


def create(folder):
    folder.mkdir(parents=True, exist_ok=True)
    model, image = folder / "sample.glb", folder / "sample.png"
    if model.exists() or image.exists():
        raise FileExistsError("Choose a directory without sample.glb or sample.png.")
    body = trimesh.creation.cylinder(radius=.48, height=1.4, sections=64)
    lid = trimesh.creation.cylinder(radius=.5, height=.15, sections=64)
    lid.apply_translation((0, 0, .78))
    canister = trimesh.util.concatenate([body, lid])
    canister.apply_transform(trimesh.transformations.rotation_matrix(-1.57079632679, [1, 0, 0]))
    canister.export(model)
    art = Image.new("RGBA", (512, 512))
    pen = ImageDraw.Draw(art)
    pen.rounded_rectangle((143, 76, 369, 446), radius=24, fill="#155967")
    pen.rectangle((143, 204, 369, 306), fill="#f5c66c")
    pen.ellipse((225, 224, 287, 286), fill="#155967")
    pen.rounded_rectangle((136, 58, 376, 100), radius=12, fill="#ef8748")
    pen.ellipse((136, 48, 376, 78), fill="#ffb573")
    art.save(image)
    print(len(canister.faces), "triangles;", model, image)


if __name__ == "__main__":
    create(Path(sys.argv[1]))
