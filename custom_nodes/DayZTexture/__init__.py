from functools import lru_cache
from pathlib import Path
import shutil

import folder_paths
import numpy as np
from PIL import Image, ImageDraw
import torch
import trimesh
import xatlas

from .bake import TextureBake


def input_path(name, extensions=(".glb", ".obj")):
    root = Path(folder_paths.get_input_directory()).resolve()
    if ":" in name or Path(name).is_absolute() or ".." in Path(name).parts:
        raise ValueError("Use a relative file within ComfyUI/input.")
    path = (root / name).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() not in extensions or not path.is_file():
        raise ValueError("Missing or unsupported ComfyUI input file.")
    return path


class TextureMeshInput:
    @classmethod
    def INPUT_TYPES(cls):
        options = sorted(
            p.relative_to(folder_paths.get_input_directory()).as_posix()
            for p in Path(folder_paths.get_input_directory()).rglob("*")
            if p.is_file() and p.suffix.lower() in {".glb", ".obj"}
        )
        return {"required": {"mesh": (options,)}}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("mesh_file",)
    FUNCTION = "select"
    CATEGORY = "DayZ/Texture"

    @classmethod
    def IS_CHANGED(cls, mesh):
        return input_path(mesh).stat().st_mtime_ns

    def select(self, mesh):
        input_path(mesh)
        return (mesh,)


class TextureMeshPrepare:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "mesh_file": ("STRING", {"forceInput": True}),
            "uv": (["auto", "unwrap"],),
        }}

    RETURN_TYPES = ("TRIMESH",)
    FUNCTION = "prepare"
    CATEGORY = "DayZ/Texture"

    def prepare(self, mesh_file, uv):
        path = input_path(mesh_file)
        # A stream with an empty resolver cannot look up arbitrary companion files.
        with path.open("rb") as stream:
            mesh = trimesh.load(stream, file_type=path.suffix[1:].lower(), resolver={},
                                force="mesh", process=False, skip_materials=path.suffix.lower() == ".obj")
        if (not len(mesh.faces) or not np.isfinite(mesh.vertices).all()
                or not np.isfinite(mesh.face_normals).all() or max(mesh.extents) <= 0):
            raise ValueError("Mesh has no usable triangular geometry.")
        valid = mesh.nondegenerate_faces()
        if not valid.any():
            raise ValueError("Mesh has no nondegenerate faces.")
        invalid = int(np.count_nonzero(~valid))
        if invalid:
            print(f"DayZ Texture: {invalid} degenerate triangles detected. Source topology retained.")
        if not mesh.is_winding_consistent:
            print("DayZ Texture: inconsistent triangle winding detected. Source topology retained.")
        coords = getattr(mesh.visual, "uv", None)
        if uv == "auto" and coords is not None and len(coords) == len(mesh.vertices):
            if np.isfinite(coords).all() and coords.min() >= 0 and coords.max() <= 1:
                tri = coords[mesh.faces]
                ab, ac = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
                uv_area = ab[:, 0] * ac[:, 1] - ab[:, 1] * ac[:, 0]
                if np.all(np.abs(uv_area[valid]) > 1e-12):
                    return (mesh,)
        print(f"DayZ Texture: generating UVs for {len(mesh.faces):,} triangles.")
        atlas = xatlas.Atlas()
        pending = [np.arange(len(mesh.faces))]
        source_vertices = []
        while pending:
            indices = pending.pop()
            if len(indices) > 48000:
                centers = mesh.triangles_center[indices]
                axis = np.argmax(np.ptp(centers, axis=0))
                sorted_indices = indices[np.argsort(centers[:, axis], kind="stable")]
                pending.extend(np.array_split(sorted_indices, 2))
                continue
            subset = mesh.faces[indices]
            vertex_ids, inverse = np.unique(subset, return_inverse=True)
            vertices = mesh.vertices[vertex_ids].astype(np.float32)
            atlas.add_mesh(vertices, inverse.reshape(subset.shape).astype(np.uint32))
            source_vertices.append(vertex_ids)
        pack = xatlas.PackOptions()
        pack.padding = 4
        atlas.generate(pack_options=pack)
        vertices, indices, coords, offset = [], [], [], 0
        for index, vertex_ids in enumerate(source_vertices):
            lookup, faces, uv = atlas[index]
            vertices.append(mesh.vertices[vertex_ids[lookup]])
            indices.append(faces.astype(np.int64) + offset)
            coords.append(uv)
            offset += len(lookup)
        prepared = trimesh.Trimesh(
            vertices=np.concatenate(vertices), faces=np.concatenate(indices), process=False,
        )
        if len(prepared.faces) != len(mesh.faces):
            raise ValueError("UV generation changed the triangle count.")
        prepared.visual = trimesh.visual.texture.TextureVisuals(uv=np.concatenate(coords))
        return (prepared,)


@lru_cache(maxsize=1)
def segmentation_session():
    import cv2
    model = Path(folder_paths.models_dir) / "background_removal" / "u2netp.onnx"
    return cv2.dnn.readNetFromONNX(str(model))


class TextureReference:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "image": ("IMAGE",), "mask": ("MASK",),
            "background": (["auto", "alpha only", "keep"],),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "prepare"
    CATEGORY = "DayZ/Texture"

    def prepare(self, image, mask, background):
        source = Image.fromarray((image[0].clamp(0, 1).cpu().numpy() * 255).astype(np.uint8))
        alpha = Image.new("L", source.size, 255)
        if background != "keep":
            if tuple(mask.shape[-2:]) == (source.height, source.width) and torch.any(mask > 0):
                alpha = Image.fromarray(((1 - mask[0].clamp(0, 1).cpu().numpy()) * 255).astype(np.uint8))
            elif background == "auto":
                session = segmentation_session()
                pixels = np.asarray(source.resize((320, 320), Image.Resampling.LANCZOS), dtype=np.float32)
                pixels /= max(float(pixels.max()), 1.0)
                pixels = (pixels - np.array([.485, .456, .406], np.float32)) / np.array([.229, .224, .225], np.float32)
                session.setInput(pixels.transpose(2, 0, 1)[None])
                prediction = session.forward()[0, 0]
                low, high = prediction.min(), prediction.max()
                if high - low <= 1e-6:
                    raise ValueError("Background removal returned an empty mask. Use a transparent PNG.")
                normalized = ((prediction - low) / (high - low) * 255).astype(np.uint8)
                alpha = Image.fromarray(normalized).resize(source.size, Image.Resampling.LANCZOS)
        box = alpha.point(lambda value: 255 if value >= 96 else 0).getbbox()
        if box is None:
            raise ValueError("Reference has no visible foreground.")
        source = Image.composite(source, Image.new("RGB", source.size, (194, 194, 194)), alpha)
        source = source.crop(box)
        source.thumbnail((448, 448), Image.Resampling.LANCZOS)
        frame = Image.new("RGB", (512, 512), (194, 194, 194))
        frame.paste(source, ((512 - source.width) // 2, (512 - source.height) // 2))
        return (torch.from_numpy(np.array(frame)).float().div(255).unsqueeze(0),)


class TextureUVLabel:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "texture": ("IMAGE",),
            "label_png": ("STRING", {"default": "", "tooltip": "Optional transparent PNG laid out over the whole UV atlas. Enter its filename from the input folder."}),
        }}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "apply"
    CATEGORY = "DayZ/Texture"

    @classmethod
    def IS_CHANGED(cls, label_png, **kwargs):
        if label_png.strip():
            return input_path(label_png.strip(), (".png",)).stat().st_mtime_ns
        return ""

    def apply(self, texture, label_png):
        if not label_png.strip():
            return (texture,)
        path = input_path(label_png.strip(), (".png",))
        with Image.open(path) as source:
            if source.format != "PNG" or ("A" not in source.getbands() and "transparency" not in source.info):
                raise ValueError("Label must be a transparent PNG aligned to the UV atlas.")
            label = source.convert("RGBA").resize((texture.shape[2], texture.shape[1]), Image.Resampling.LANCZOS)
        overlay = torch.from_numpy(np.array(label)).to(texture).div(255).unsqueeze(0)
        return (torch.lerp(texture, overlay[..., :3], overlay[..., 3:]),)


class TextureExport:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "mesh_file": ("STRING", {"forceInput": True}),
            "mode": (["AI Paint", "Preserve GLB"],),
        }, "optional": {
            "mesh": ("TRIMESH", {"lazy": True}),
            "renderer": ("MESHRENDER", {"lazy": True}),
        }}

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("glb_path",)
    FUNCTION = "save"
    OUTPUT_NODE = True
    CATEGORY = "DayZ/Texture"

    def check_lazy_status(self, mesh_file, mode, mesh=None, renderer=None):
        if mode == "AI Paint":
            return [name for name, value in {"mesh": mesh, "renderer": renderer}.items() if value is None]
        return []

    def save(self, mesh_file, mode, mesh=None, renderer=None):
        source = input_path(mesh_file)
        root = Path(folder_paths.get_output_directory()) / "DayZ AI Texture" / source.stem
        root.mkdir(parents=True, exist_ok=True)
        counter = 1
        while True:
            run = root / f"{counter:03d}"
            try:
                run.mkdir()
                break
            except FileExistsError:
                counter += 1
        glb = run / f"{source.stem}.glb"
        if mode == "Preserve GLB":
            if source.suffix.lower() != ".glb":
                raise ValueError("Preserve GLB requires a GLB input.")
            shutil.copyfile(source, glb)
            return (glb.relative_to(folder_paths.get_output_directory()).as_posix(),)
        mesh.export(glb, file_type="glb")
        material = mesh.visual.material
        material.image.convert("RGB").save(run / "Base Color.png")
        size = 384
        contact = Image.new("RGB", (size * 2, (size + 24) * 2), (35, 40, 46))
        draw = ImageDraw.Draw(contact)
        for index, (name, elev, azim) in enumerate([
            ("Front", 0, 0), ("Back", 0, 180), ("Side", 0, 90), ("Top", 90, 0),
        ]):
            _, clip = renderer.get_pos_from_mvp(elev, azim, None, None)
            raster, _ = renderer.raster_rasterize(clip, renderer.pos_idx, (size, size))
            uv, _ = renderer.raster_interpolate(renderer.vtx_uv, raster, renderer.uv_idx)
            texture = renderer.tex.permute(2, 0, 1).unsqueeze(0)
            sampled = torch.nn.functional.grid_sample(
                texture, uv[..., :2].reshape(1, size, size, 2).mul(2).sub(1),
                padding_mode="border", align_corners=True,
            )[0].permute(1, 2, 0)
            background = sampled.new_tensor([.14, .16, .18])
            frame = torch.where(raster[0, ..., -1:] > 0, sampled, background)
            rgb = Image.fromarray((frame.clamp(0, 1).mul(255).to(torch.uint8).cpu().numpy()))
            rgb.save(run / f"{name}.png")
            x, y = (index % 2) * size, (index // 2) * (size + 24)
            contact.paste(rgb, (x, y))
            draw.text((x + 12, y + size + 4), name, fill="white")
        contact.save(run / "Views.png")
        subfolder = run.relative_to(folder_paths.get_output_directory()).as_posix()
        return {"ui": {"images": [{"filename": "Views.png", "subfolder": subfolder, "type": "output"}]},
                "result": (f"{subfolder}/{glb.name}",)}


WEB_DIRECTORY = "./web"

NODE_CLASS_MAPPINGS = {
    "DayZTextureBake": TextureBake,
    "DayZTextureMeshInput": TextureMeshInput,
    "DayZTextureMeshPrepare": TextureMeshPrepare,
    "DayZTextureReference": TextureReference,
    "DayZTextureUVLabel": TextureUVLabel,
    "DayZTextureExport": TextureExport,
}
NODE_DISPLAY_NAME_MAPPINGS = {
    "DayZTextureBake": "Stream Multi-View UV Bake",
    "DayZTextureMeshInput": "Select GLB / OBJ",
    "DayZTextureMeshPrepare": "Validate Mesh and Prepare UV",
    "DayZTextureReference": "Prepare Reference Background",
    "DayZTextureUVLabel": "Optional Exact UV Label",
    "DayZTextureExport": "Export GLB, Base Color and Views",
}
