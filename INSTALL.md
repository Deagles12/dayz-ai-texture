# Windows setup (separate checkout only)

Target: 64-bit Python 3.12, Git, NVIDIA GPU/driver suitable for CUDA 12.6, PowerShell. Do **not** install these pins into ComfyUI Desktop or a shared Python environment. The version pins reproduce the original environment, not a recommendation to expose an older server to the network. Review third-party code, licenses and binary wheels before installation.

From this repository in a PowerShell terminal:

```powershell
$ui = Join-Path $HOME 'ComfyUI-paint-isolated'
git clone --branch v0.3.40 --depth 1 https://github.com/Comfy-Org/ComfyUI.git $ui
$wrapper = Join-Path $ui 'custom_nodes/ComfyUI-Hunyuan3DWrapper'
git clone https://github.com/kijai/ComfyUI-Hunyuan3DWrapper.git $wrapper
git -C $wrapper checkout --detach 2609efa38f6a98292476f714839b7c1e5f9b699a
py -3.12 -m venv "$ui/.venv"
./tools/setup.ps1 -ComfyRoot $ui
./tools/setup.ps1 -ComfyRoot $ui -Install
```

The first pass verifies revisions, patch applicability and the venv. The second installs the PyTorch CUDA 12.6 trio, both requirements files constrained by this repository, and the wrapper's matching rasterizer wheel. It checks imports and dependencies, patches the isolated wrapper and copies the nodes without replacing an existing node folder. The constraints are not a complete lockfile. If the CUDA probe prints False, check your driver and interpreter before painting. Use a fresh folder for any retry after partial installation.

## Weights and first run

1. Review [Hunyuan3D-2 terms and weights](https://huggingface.co/tencent/Hunyuan3D-2). The wrapper may download the turbo model on first queue. For offline use stage the complete **hunyuan3d-paint-v2-0-turbo** folder under **models/diffusers/**, with the UNet safetensors, VAE, text encoder, tokenizer, scheduler and feature extractor. A partial directory can prevent automatic download. Only load trusted files.
2. Copy the two files from **examples/canister/** to **input/**. This transparent reference works with **alpha only**; **keep** also avoids segmentation. For automatic removal on opaque photos, obtain [u2netp.onnx](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx) separately for **models/background_removal/**.
3. Start locally, then import **DayZ_AI_Texture_Workflow.json** from this repository.

```powershell
Set-Location $ui
.\.venv\Scripts\python.exe main.py --listen 127.0.0.1 --disable-api-nodes --auto-launch
```

Select the mesh and reference explicitly, then queue. Check the four previews, atlas seams and embedded GLB material against the standalone PNG. If memory is tight, close competing workloads and reduce the UV texture size first. Keep all six cameras in the same order. The supplied compatibility patch targets rasterization only, not CPU diffusion.

## What was verified

The [wrapper revision](https://github.com/kijai/ComfyUI-Hunyuan3DWrapper/tree/2609efa38f6a98292476f714839b7c1e5f9b699a) includes the cp312 torch260 wheel, the patch passes git apply --check and the installer parses in PowerShell. Fresh installation and end-to-end diffusion on this combination are unverified. The previous README pointed at a ComfyUI commit rather than a wrapper commit.

No weights, third-party wheels or external repositories are installed by the tests. The [wrapper license](https://github.com/kijai/ComfyUI-Hunyuan3DWrapper/blob/2609efa38f6a98292476f714839b7c1e5f9b699a/LICENSE.txt) has territorial and redistribution restrictions. Do not bundle the wrapper, compatibility patch, weights or historical examples in a release without rights review. This repository does not grant a new license.
