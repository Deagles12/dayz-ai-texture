"""Compare buffering all camera maps against a streaming reduction. No model required."""
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

from PIL import Image
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_nodes" / "DayZTexture"))
from bake import TextureBake


class Fixture:
    def __init__(self, device):
        self.device = device
        self.x = torch.arange(1024, device=device).view(1, -1, 1)

    def back_project(self, image, elevation, azimuth):
        # Staggered coverage, like six overlapping strips on a static atlas.
        color = image.getpixel((0, 0))[0] / 255
        rgb = torch.full((1024, 1024, 3), color, device=self.device)
        confidence = ((self.x - azimuth * 128).abs() < 256).expand(1024, -1, -1).float()
        return rgb, confidence, torch.zeros_like(confidence)


def buffered(images, renderer, cfg):
    maps = []
    for frame, az, weight in zip(images, cfg["selected_camera_azims"], cfg["selected_view_weights"]):
        image = Image.fromarray(frame.clamp(0, 1).mul(255).byte().numpy())
        rgb, conf, boundary = renderer.back_project(image, 0, az)
        maps.append((rgb, conf.pow(4) * weight, boundary))
    total, coverage = torch.zeros_like(rgb), torch.zeros_like(conf)
    for rgb, score, _ in maps:
        total.addcmul_(rgb, score)
        coverage.add_(score)
    return (total / coverage.clamp_min(1e-8)).unsqueeze(0).cpu(), coverage.squeeze(-1).gt(1e-8).cpu().float(), renderer


def measure(fn, args, cuda):
    samples, peaks = [], []
    for i in range(12):
        if cuda:
            torch.cuda.synchronize()
            torch.cuda.reset_peak_memory_stats()
            baseline = torch.cuda.memory_allocated()
        start = perf_counter()
        result = fn(*args)
        if cuda:
            torch.cuda.synchronize()
            peaks.append(torch.cuda.max_memory_allocated() - baseline)
        samples.append(1000 * (perf_counter() - start))
    print(fn.__name__, "median ms", round(median(samples[2:]), 2),
          "peak allocated delta MiB", round(max(peaks[2:]) / 2**20, 2) if cuda else "n/a")
    return result


if __name__ == "__main__":
    cuda = torch.cuda.is_available()
    print(torch.__version__, torch.cuda.get_device_name() if cuda else "CPU")
    images = torch.linspace(.1, .9, 6).view(6, 1, 1, 1).expand(-1, 512, 512, 3)
    config = dict(selected_camera_azims=list(range(6)), selected_camera_elevs=[0]*6,
                  selected_view_weights=[1, .35, .65, .35, .2, .12])
    args = (images, Fixture("cuda" if cuda else "cpu"), config)
    a = measure(buffered, args, cuda)
    b = measure(TextureBake().process, args, cuda)
    torch.testing.assert_close(a[:2], b[:2])
    print("Color + mask match the buffered reference.")
