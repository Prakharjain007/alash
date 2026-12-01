"""One-time: make the optional scene model (chapter names such as Haldi or Reception).

Needs PyTorch and open_clip (`pip install torch open_clip_torch`) and an internet connection once,
to download OpenCLIP ViT-B-32 trained on LAION-2B (MIT licence). Writes:

  models/scene_clip_visual.onnx   image encoder (~350 MB fp32)
  models/scene_labels.npz         label names and their text embeddings

After that the app names chapters fully offline. Edit LABELS to add your own ceremonies.
"""

from pathlib import Path

import numpy as np

LABELS = {
    "Haldi": ["a haldi ceremony with turmeric paste on the bride or groom", "people applying yellow turmeric at an indian wedding"],
    "Mehendi": ["a mehendi ceremony with henna on hands", "a bride's hands with henna designs"],
    "Sangeet": ["a sangeet night with dancing on a stage", "people dancing at an indian wedding party"],
    "Baraat": ["a baraat procession with the groom on a horse", "a wedding procession with a band in the street"],
    "Pheras": ["a hindu wedding ceremony around the sacred fire", "a mandap with the couple at the fire ritual"],
    "Muhurtham": ["a south indian wedding ceremony with the thali", "a priest performing a temple style wedding"],
    "Ceremony": ["a wedding ceremony with the couple at the altar", "the bride and groom exchanging garlands"],
    "Couple portraits": ["a posed portrait of the bride and groom outdoors", "the couple posing together for photos"],
    "Getting ready": ["the bride getting ready with makeup", "the groom getting dressed"],
    "Reception": ["a wedding reception with guests and a stage", "guests at a dinner party in a banquet hall"],
    "Details": ["close up of wedding jewellery or decor", "flowers and decorations at a wedding venue"],
    "other": ["a photo", "people at an event"],
}
MODEL, PRETRAINED = "ViT-B-32", "laion2b_s34b_b79k"


def main() -> None:
    import open_clip
    import torch

    model, _, _ = open_clip.create_model_and_transforms(MODEL, pretrained=PRETRAINED)
    tokenizer = open_clip.get_tokenizer(MODEL)
    model.eval()
    out = Path(__file__).resolve().parent.parent / "models"
    with torch.no_grad():
        names, embs = [], []
        for name, prompts in LABELS.items():
            t = model.encode_text(tokenizer(prompts)).float()
            t = t / t.norm(dim=-1, keepdim=True)
            m = t.mean(0)
            names.append(name)
            embs.append((m / m.norm()).numpy())
        np.savez(out / "scene_labels.npz", names=np.array(names), embeddings=np.stack(embs))

        class Visual(torch.nn.Module):
            def __init__(self, m):
                super().__init__()
                self.m = m

            def forward(self, x):
                return self.m.encode_image(x)

        torch.onnx.export(Visual(model), torch.randn(1, 3, 224, 224), str(out / "scene_clip_visual.onnx"),
                          input_names=["image"], output_names=["embedding"],
                          dynamic_axes={"image": {0: "batch"}, "embedding": {0: "batch"}}, opset_version=17)
    print("Scene model written to", out)


if __name__ == "__main__":
    main()
