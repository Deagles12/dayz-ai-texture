# DayZ AI Texture

**Local reference-image-to-UV texturing for existing GLB and OBJ meshes using ComfyUI.**

Generate six views with Hunyuan3D-Paint, bake a Base Color texture into the mesh UVs, and export a textured GLB, PNG atlas and four-view preview. This workflow is not restricted to DayZ models. It textures existing geometry; it does not generate new geometry or a complete PBR material set.

## English quick start

1. Set up an isolated ComfyUI v0.3.40 environment with Python 3.12, PyTorch 2.6.0+cu126 and the pinned Hunyuan3D wrapper described below.
2. Apply the rasterizer compatibility patch and install the included `DayZTexture` custom nodes.
3. Obtain model weights from their official upstream sources and import `DayZ_AI_Texture_Workflow.json`.
4. Select your own GLB/OBJ mesh and reference image, then queue the workflow. Outputs are written under `ComfyUI/output/DayZ AI Texture/`.

[Windows setup and verified pins](INSTALL.md) · [Changes](CHANGELOG.md)

This works on static, self-contained meshes; no game installation is needed. AI Paint flattens scene geometry and generates Base Color only, not full PBR or an animation-preserving export. Preserve GLB copies the original bytes without painting. Use trusted inputs on a local-only server. For overlapping or mirrored UV islands choose **unwrap**: auto checks bounds and triangle area, not all chart collisions. Keep the reference facing the model's front and change camera order only through the shared camera node. Exact labels need a transparent PNG matching the final atlas.

**Try it:** copy [sample.glb](examples/canister/sample.glb) and [sample.png](examples/canister/sample.png) into ComfyUI/input. These are procedural inputs, not model outputs. Regenerate in an empty folder with `python tools/example.py output`. The [previous four-view result](examples/MetaVitamin_Catalyst/Views.png) predates the new bake.

### UV merge benchmark

Run `python tools/benchmark.py` and `python -m unittest discover -s tests -v` inside a Python environment with torch, numpy, scipy, Pillow, trimesh and xatlas. Neither needs weights. The benchmark uses six synthetic 512px views, a 1024² atlas and matching reductions, two warmups and ten synchronized observations per method. GPU memory is the peak incremental PyTorch allocation, not system VRAM. Local run on an RTX 3060 12 GB, Python 3.13.12 and torch 2.12.1+cu130:

| Reduction | Peak allocated | Median |
| --- | ---: | ---: |
| Buffered reference | 156 MiB | 7.49 ms |
| Streaming node | 36 MiB | 7.10 ms |

The color and coverage tensors agreed within torch test tolerances. This compares allocation strategies on synthetic projections, not the entire upstream node, actual rasterization, diffusion speed or visual quality. Timing differences may be noise. The test environment lacks a matching native rasterizer, so no fresh end-to-end time is reported.

**Historical example (prior graph):** one end-to-end run on an RTX 3060 12 GB took 75 seconds with a 1024×1024 Base Color atlas and a 370,732-triangle mesh. This is a single recorded test, not a general performance guarantee. CUDA rasterization fell back to CPU while diffusion ran on GPU.

Dependencies, upstream model weights and patches retain their respective licenses. Use only meshes and images you are authorized to process and redistribute. Review the upstream Tencent Hunyuan license before redistribution or commercial use.

## Детальна інструкція українською

Локальний workflow ComfyUI для текстурування наявного GLB або OBJ за референсом PNG/JPG. Hunyuan3D-Paint створює шість ракурсів, а вузол DayZTextureBake запікає їх в UV. На виході є GLB, окрема Base Color PNG та прев’ю спереду, ззаду, збоку і зверху.

![MetaVitamin Catalyst з чотирьох ракурсів](examples/MetaVitamin_Catalyst/Views.png)

## Сумісне середовище Windows

Цільова конфігурація використовує [ComfyUI v0.3.40](https://github.com/Comfy-Org/ComfyUI/tree/v0.3.40), Python 3.12.15, PyTorch 2.6.0+cu126 і [ComfyUI-Hunyuan3DWrapper](https://github.com/kijai/ComfyUI-Hunyuan3DWrapper/tree/2609efa38f6a98292476f714839b7c1e5f9b699a). Встанови окремо від наявного ComfyUI Desktop.

1. Створи Python 3.12 venv усередині окремого ComfyUI. Встанови `torch==2.6.0`, `torchvision==0.21.0` і `torchaudio==2.6.0` з індексу `https://download.pytorch.org/whl/cu126`.
2. Клонуй Wrapper у `ComfyUI/custom_nodes` і зафіксуй його на `2609efa38f6a98292476f714839b7c1e5f9b699a`. У цьому каталозі застосуй `git apply /шлях/до/репозиторію/patches/rasterizer-cpu-fallback.patch`. Скопіюй `custom_nodes/DayZTexture` з цього репозиторію в `ComfyUI/custom_nodes`.
3. У той самий venv встанови залежності з `requirements.txt` ComfyUI і Wrapper з обмеженнями `-c constraints.txt` із цього репозиторію. Потім встанови колесо Wrapper `wheels/custom_rasterizer-0.1.0+torch260.cuda126-cp312-cp312-win_amd64.whl`.
4. З [Tencent Hunyuan3D-2](https://huggingface.co/tencent/Hunyuan3D-2/tree/main/hunyuan3d-paint-v2-0-turbo) завантаж `hunyuan3d-paint-v2-0-turbo` в `ComfyUI/models/diffusers`. Для цієї версії Wrapper потрібні конфіги й ваги каталогів `unet` (safetensors), `vae`, `text_encoder`, `tokenizer`, `scheduler` та `feature_extractor`. Офіційний [u2netp.onnx](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx) поклади в `ComfyUI/models/background_removal`.
5. Запусти `.venv\Scripts\python.exe main.py --listen 127.0.0.1 --disable-api-nodes --auto-launch` з каталогу ComfyUI.

Патч перевіряє підтримку GPU в растеризаторі. На RTX 3060 колесо повернуло CUDA 209, тому граф використав CPU-режим растеризатора. Дифузія працювала на GPU.

## Запуск workflow

1. Імпортуй `DayZ_AI_Texture_Workflow.json`.
2. Вибери меш у **Select GLB / OBJ** і референс у **Select reference PNG / JPG**. Вбудовані назви файлів у графі належать локальному тесту. Заміни їх своїми файлами.
3. Натисни **Queue Prompt**. Результати з’являться в `ComfyUI/output/DayZ AI Texture/<назва моделі>/<номер запуску>`.

`texture_size` задає роздільність UV-атласу, типово 1024. `view_size`, `steps` і `seed` керують генерацією ракурсів. **Preserve GLB** копіює готовий GLB з матеріалами. **Optional exact UV label** приймає ім’я прозорого PNG із каталогу input, розкладеного по UV-атласу.

## Збережений тест

Перший повний прогін через локальну чергу на RTX 3060 12 GB тривав 75 секунд. GLB зберіг геометрію 370 732 трикутників. Вбудований Base Color збігається з окремою PNG 1024×1024. Граф генерує Base Color.
