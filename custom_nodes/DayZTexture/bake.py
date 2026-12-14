"""Stream one camera projection at a time into the shared UV atlas."""
import math

import torch
from PIL import Image


class TextureBake:
    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {"images": ("IMAGE",), "renderer": ("MESHRENDER",),
                             "camera_config": ("HY3DCAMERA",)}}

    RETURN_TYPES = ("IMAGE", "MASK", "MESHRENDER")
    RETURN_NAMES = ("texture", "mask", "renderer")
    FUNCTION = "process"
    CATEGORY = "DayZ/Texture"

    @torch.no_grad()
    def process(self, images, renderer, camera_config):
        azimuths = camera_config["selected_camera_azims"]
        elevations = camera_config["selected_camera_elevs"]
        weights = camera_config["selected_view_weights"]
        if not (images.ndim == 4 and images.shape[-1] == 3 and
                len(images) == len(azimuths) == len(elevations) == len(weights) > 0):
            raise ValueError("Need exactly one RGB image and weight for each camera.")
        if not all(math.isfinite(w) and w >= 0 for w in weights) or not any(weights):
            raise ValueError("Use finite, nonnegative camera weights with at least one positive value.")

        total = None
        for pixels, azimuth, elevation, weight in zip(images, azimuths, elevations, weights):
            if not weight:
                continue
            image = Image.fromarray(pixels.clamp(0, 1).mul(255).byte().cpu().numpy())
            rgb, confidence, boundary = renderer.back_project(image, elevation, azimuth)
            del boundary
            if total is None:
                total = torch.zeros_like(rgb, dtype=torch.float32)
                coverage = torch.zeros_like(confidence, dtype=torch.float32)
            # Include even a fully overlapping view: the better viewing angle
            # should win, not simply the first camera in the batch.
            score = confidence.float().clamp_min(0).pow_(4).mul_(weight)
            total.addcmul_(rgb, score)
            coverage.add_(score)
            del rgb, confidence, score
        mask = coverage.squeeze(-1).gt(1e-8).cpu().float()
        total.div_(coverage.clamp_min_(1e-8))
        return total.unsqueeze(0).cpu(), mask, renderer
