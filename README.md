# DayZ AI Texture

Локальний workflow ComfyUI для текстурування наявного GLB або OBJ за референсом PNG/JPG. Hunyuan3D-Paint створює шість ракурсів, а вузли kijai запікають їх в UV. На виході є GLB, окрема Base Color PNG та прев’ю спереду, ззаду, збоку і зверху.

![MetaVitamin Catalyst з чотирьох ракурсів](examples/MetaVitamin_Catalyst/Views.png)

## Сумісне середовище Windows

Робоча конфігурація використовує [ComfyUI v0.3.40](https://github.com/Comfy-Org/ComfyUI/tree/v0.3.40), Python 3.12.15, PyTorch 2.6.0+cu126 і [ComfyUI-Hunyuan3DWrapper](https://github.com/kijai/ComfyUI-Hunyuan3DWrapper/tree/2aa4d535a76e4b6acf6a94f263bc482430c396dd). Встанови окремо від наявного ComfyUI Desktop.

1. Створи Python 3.12 venv усередині окремого ComfyUI. Встанови `torch==2.6.0`, `torchvision==0.21.0` і `torchaudio==2.6.0` з індексу `https://download.pytorch.org/whl/cu126`.
2. Клонуй Wrapper у `ComfyUI/custom_nodes` і зафіксуй його на `2aa4d535a76e4b6acf6a94f263bc482430c396dd`. У цьому каталозі застосуй `git apply /шлях/до/репозиторію/patches/rasterizer-cpu-fallback.patch`. Скопіюй `custom_nodes/DayZTexture` з цього репозиторію в `ComfyUI/custom_nodes`.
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
