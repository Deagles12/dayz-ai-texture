# Run from this checkout against a fresh, isolated ComfyUI clone.
param([Parameter(Mandatory)][string]$ComfyRoot, [switch]$Install)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/..").Path
$root = (Resolve-Path $ComfyRoot).Path
$wrapper = Join-Path $root 'custom_nodes/ComfyUI-Hunyuan3DWrapper'
$dest = Join-Path $root 'custom_nodes/DayZTexture'
$patch = Join-Path $repo 'patches/rasterizer-cpu-fallback.patch'
$wheel = Join-Path $wrapper 'wheels/custom_rasterizer-0.1.0+torch260.cuda126-cp312-cp312-win_amd64.whl'
$python = Join-Path $root '.venv/Scripts/python.exe'
function Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program failed ($LASTEXITCODE)" }
}
if ((git -C $root rev-parse HEAD) -ne '866f6cdab4bd5de95ee6296d1b418c455f67f929') {
    throw 'Use the ComfyUI v0.3.40 checkout in INSTALL.md.'
}
if ((git -C $wrapper rev-parse HEAD) -ne '2609efa38f6a98292476f714839b7c1e5f9b699a') {
    throw 'Wrong wrapper revision. See INSTALL.md.'
}
if (Test-Path -LiteralPath $dest) { throw "Will not overwrite $dest" }
if (!(Test-Path -LiteralPath $wheel)) { throw 'Missing cp312 torch260 wheel.' }
Checked git @('-C', $wrapper, 'apply', '--check', $patch)
Checked $python @('-c', 'import sys; assert sys.version_info[:2] == (3, 12) and sys.prefix != sys.base_prefix and sys.maxsize > 2**32')
if (!$Install) { 'Preflight passed. Run with -Install to install locally.'; return }
Checked $python @('-m', 'pip', 'install', 'torch==2.6.0', 'torchvision==0.21.0', 'torchaudio==2.6.0', '--index-url', 'https://download.pytorch.org/whl/cu126')
Checked $python @('-m', 'pip', 'install', '-r', "$root/requirements.txt", '-r', "$wrapper/requirements.txt", '-c', "$repo/constraints.txt", $wheel)
Checked $python @('-m', 'pip', 'check')
Checked $python @('-c', 'import torch, custom_rasterizer, xatlas, cv2, trimesh; print(torch.cuda.is_available())')
Checked git @('-C', $wrapper, 'apply', $patch)
Copy-Item -LiteralPath "$repo/custom_nodes/DayZTexture" -Destination $dest -Recurse
'Nodes installed. See INSTALL.md for model files and startup.'
