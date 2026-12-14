import json
from pathlib import Path
import sys
import tempfile
import types
import unittest

import torch
import trimesh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "custom_nodes"))
paths = sys.modules["folder_paths"] = types.ModuleType("folder_paths")
import DayZTexture as nodes


class MockRenderer:
    def back_project(self, image, elev, azim):
        value = image.getpixel((0, 0))[0] / 255
        cos = torch.tensor([[[1.0], [float(azim == 90)], [0.0]]])
        return torch.full((1, 3, 3), value), cos, None


class TestNodes(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        paths.get_input_directory = lambda: temp.name
        paths.get_output_directory = lambda: temp.name
        paths.get_annotated_filepath = lambda file: str(self.base / file)

    def test_workflow(self):
        graph = json.loads((ROOT / "DayZ_AI_Texture_Workflow.json").read_text())
        by_id = {n["id"]: n for n in graph["nodes"]}
        self.assertEqual(by_id[92]["type"], "DayZTextureBake")
        for n in (79, 88, 92):
            self.assertTrue(any(a == 61 and b == n for _, a, _, b, *_ in graph["links"]))

    def test_stream(self):
        r = MockRenderer()
        cfg = dict(selected_camera_azims=[0, 90], selected_camera_elevs=[0, 0],
                   selected_view_weights=[1, .5])
        images = torch.tensor([0., 1.]).reshape(2, 1, 1, 1).expand(-1, 4, 4, 3)
        color, mask, renderer = nodes.TextureBake().process(images, r, cfg)
        self.assertIs(renderer, r)
        self.assertEqual(tuple(color.shape), (1, 1, 3, 3))
        torch.testing.assert_close(color[0, 0, :, 0], torch.tensor([1/3, 1., 0.]))
        torch.testing.assert_close(mask, torch.tensor([[1., 1., 0.]]))
        with self.assertRaises(ValueError):
            nodes.TextureBake().process(images[:1], r, cfg)

    def test_input(self):
        for path in ("../outside.glb", "mesh.txt", "C:/x.obj", "bad.glb:stream.glb"):
            with self.assertRaises(ValueError):
                nodes.TextureMeshInput().select(path)
        with self.assertRaises(ValueError):
            nodes.TextureUVLabel.IS_CHANGED("../outside.png")

    def test_cube(self):
        cube = trimesh.creation.box()
        cube.export(self.base / "model.glb")
        mesh, = nodes.TextureMeshPrepare().prepare("model.glb", "auto")
        self.assertEqual(len(mesh.faces), 12)
        self.assertTrue(((mesh.visual.uv >= 0) & (mesh.visual.uv <= 1)).all())
        output, = nodes.TextureExport().save("model.glb", "Preserve GLB")
        self.assertEqual((self.base / output).read_bytes(), (self.base / "model.glb").read_bytes())


    def test_obj_uv(self):
        (self.base / "plane.obj").write_text(
            "mtllib missing.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\n"
            "vt 0 0\nvt 1 0\nvt 0 1\nf 1/1 2/2 3/3\n")
        plane, = nodes.TextureMeshPrepare().prepare("plane.obj", "auto")
        self.assertEqual(sorted(map(tuple, plane.visual.uv)), [(0, 0), (0, 1), (1, 0)])

    def test_overlap(self):
        # A second view sees an already painted texel head on. It must contribute.
        cfg = dict(selected_camera_azims=[0, 0], selected_camera_elevs=[0, 20],
                   selected_view_weights=[1, 1])
        images = torch.tensor([0., 1.]).reshape(2, 1, 1, 1).expand(-1, 4, 4, 3)
        color, *_ = nodes.TextureBake().process(images, MockRenderer(), cfg)
        self.assertEqual(float(color[0, 0, 0, 0]), .5)
        cfg["selected_view_weights"] = [0, float("nan")]
        with self.assertRaises(ValueError):
            nodes.TextureBake().process(images, MockRenderer(), cfg)

    def test_glb_uv(self):
        model = ROOT / "examples/canister/sample.glb"
        (self.base / "sample.glb").write_bytes(model.read_bytes())
        prepared, = nodes.TextureMeshPrepare().prepare("sample.glb", "auto")
        self.assertEqual(len(prepared.faces), 512)
        prepared.export(self.base / "atlas.glb")
        loaded, = nodes.TextureMeshPrepare().prepare("atlas.glb", "auto")
        self.assertTrue(nodes.np.allclose(loaded.visual.uv, prepared.visual.uv, atol=1e-7))
