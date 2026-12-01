"""One-time: export the larger models used by the "models" and "hybrid" engines to ONNX.

Needs PyTorch, transformers and open_clip in a separate environment (not the app's), e.g.:

  uv venv .venv-export --python 3.12
  uv pip install --python .venv-export/Scripts/python.exe torch --index-url https://download.pytorch.org/whl/cpu
  uv pip install --python .venv-export/Scripts/python.exe transformers open_clip_torch onnx onnxruntime pillow "numpy<2"
  .venv-export/Scripts/python.exe tools/export_models.py

Writes to models/ (all licences allow commercial use):
  dinov2_small.onnx        DINOv2 ViT-S/14 (Meta, Apache-2.0): scene fingerprints for bursts and taste
  siglip2_vision.onnx      SigLIP 2 B/16-224 image tower (Google, Apache-2.0): zero-shot checks and scenes
  siglip2_text.npz         the prompt embeddings, made once here (so the app has no text model)
  clip_aesthetic.onnx      CLIP ViT-B/32 (OpenAI, MIT) + LAION aesthetic head v1 (MIT): aesthetic score
  auraface_ft.onnx         fine-tuned AuraFace (Apache-2.0 base) from ml/runs/round2: people
"""

from __future__ import annotations

import io
import json
import sys
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "models"
AURAFACE = ROOT.parent / "ml" / "runs" / "round2" / "finetuned.onnx"
AESTHETIC_HEAD = "https://github.com/LAION-AI/aesthetic-predictor/raw/main/sa_0_4_vit_b_32_linear.pth"

# Prompt pairs: (good, bad). The app compares the two and uses the share that goes to "bad".
PHOTO_PAIRS = {
    "sharp": ("a sharp, in-focus photograph", "a blurry, out-of-focus photograph"),
    "exposure": ("a well exposed photograph", "a badly overexposed or underexposed photograph"),
}
FACE_PAIRS = {
    "eyes": ("a close-up of a face with both eyes open", "a close-up of a face with the eyes closed"),
    "mouth": ("a close-up of a face with the mouth closed or smiling", "a close-up of a face talking with the mouth open"),
    "smile": ("a close-up of a face with a neutral expression", "a close-up of a smiling face"),
}
SCENES = {
    "Haldi": ["a haldi ceremony with turmeric paste on the bride or groom"],
    "Mehendi": ["a mehendi ceremony with henna on hands"],
    "Sangeet": ["a sangeet night with dancing on a stage"],
    "Baraat": ["a baraat procession with the groom on a horse"],
    "Pheras": ["a hindu wedding ceremony around the sacred fire"],
    "Ceremony": ["a wedding ceremony with the couple exchanging garlands"],
    "Couple portraits": ["a posed portrait of the bride and groom"],
    "Getting ready": ["the bride getting ready with makeup"],
    "Reception": ["a wedding reception with guests and a stage"],
    "Details": ["close up of wedding jewellery, flowers or decor"],
    "other": ["a photo of people at an event"],
}


def export(module, example, path: Path, outputs: list[str]) -> None:
    import torch

    module.eval()
    with torch.no_grad():
        torch.onnx.export(module, example, str(path), input_names=["image"], output_names=outputs,
                          dynamic_axes={"image": {0: "n"}, **{o: {0: "n"} for o in outputs}},
                          opset_version=17, dynamo=False)
    print(f"  wrote {path.name} ({path.stat().st_size / 2**20:.0f} MB)", flush=True)


def dinov2() -> None:
    import torch
    from transformers import AutoModel

    model = AutoModel.from_pretrained("facebook/dinov2-small")

    class Cls(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.m = model

        def forward(self, x):
            return self.m(pixel_values=x).pooler_output

    export(Cls(), torch.randn(1, 3, 224, 224), OUT / "dinov2_small.onnx", ["embedding"])


def siglip2() -> None:
    import torch
    from transformers import AutoModel, AutoTokenizer

    name = "google/siglip2-base-patch16-224"
    model = AutoModel.from_pretrained(name)
    tok = AutoTokenizer.from_pretrained(name)

    def feats(out):
        return out if torch.is_tensor(out) else out.pooler_output

    with torch.no_grad():
        def text(prompts: list[str]) -> np.ndarray:
            batch = tok([p.lower() for p in prompts], padding="max_length", max_length=64, return_tensors="pt")
            t = feats(model.get_text_features(**batch))
            return torch.nn.functional.normalize(t, dim=-1).numpy()

        arrays = {"logit_scale": np.array(float(model.logit_scale.exp()))}
        for key, pair in {**PHOTO_PAIRS, **FACE_PAIRS}.items():
            arrays[f"pair_{key}"] = text(list(pair))
        names, embs = [], []
        for label, prompts in SCENES.items():
            e = text(prompts).mean(0)
            names.append(label)
            embs.append(e / np.linalg.norm(e))
        arrays["scene_names"] = np.array(names)
        arrays["scene_embeddings"] = np.stack(embs)
        np.savez(OUT / "siglip2_text.npz", **arrays)

    class Vision(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.m = model

        def forward(self, x):
            return torch.nn.functional.normalize(feats(self.m.get_image_features(pixel_values=x)), dim=-1)

    export(Vision(), torch.randn(1, 3, 224, 224), OUT / "siglip2_vision.onnx", ["embedding"])


def clip_aesthetic() -> None:
    import open_clip
    import torch

    model, _, _ = open_clip.create_model_and_transforms("ViT-B-32", pretrained="openai")
    head = torch.nn.Linear(512, 1)
    with urllib.request.urlopen(AESTHETIC_HEAD, timeout=60) as r:
        head.load_state_dict(torch.load(io.BytesIO(r.read()), map_location="cpu"))

    class Aesthetic(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.m, self.h = model, head

        def forward(self, x):
            e = torch.nn.functional.normalize(self.m.encode_image(x), dim=-1)
            return self.h(e).squeeze(-1)

    export(Aesthetic(), torch.randn(1, 3, 224, 224), OUT / "clip_aesthetic.onnx", ["score"])


def auraface() -> None:
    import onnx

    if not AURAFACE.exists():
        print(f"  skipped AuraFace: {AURAFACE} not found", flush=True)
        return
    model = onnx.load(str(AURAFACE))  # pulls in the external weights file next to it
    onnx.save(model, str(OUT / "auraface_ft.onnx"))
    print(f"  wrote auraface_ft.onnx ({(OUT / 'auraface_ft.onnx').stat().st_size / 2**20:.0f} MB)", flush=True)


def main() -> None:
    steps = {"dinov2": dinov2, "siglip2": siglip2, "aesthetic": clip_aesthetic, "auraface": auraface}
    chosen = sys.argv[1:] or list(steps)
    for name in chosen:
        print(f"Exporting {name}...", flush=True)
        steps[name]()
    (OUT / "deep_models.json").write_text(json.dumps({
        "dinov2": {"file": "dinov2_small.onnx", "size": 224, "mean": [0.485, 0.456, 0.406], "std": [0.229, 0.224, 0.225]},
        "siglip2": {"file": "siglip2_vision.onnx", "size": 224, "mean": [0.5, 0.5, 0.5], "std": [0.5, 0.5, 0.5]},
        "aesthetic": {"file": "clip_aesthetic.onnx", "size": 224, "mean": [0.48145466, 0.4578275, 0.40821073],
                      "std": [0.26862954, 0.26130258, 0.27577711]},
        "auraface": {"file": "auraface_ft.onnx", "size": 112},
    }, indent=1))
    print("Done.")


if __name__ == "__main__":
    main()
