# ================================================
# emergency_clip.py - zero-shot emergency scene recognition with CLIP
#
# The BiGRU only knows the 4 groups it was trained on (UCF-Crime). CLIP
# (ViT-B/32, trained on 2 billion image-text pairs, LAION-2B) can score a frame
# against any text description, so it adds emergencies UCF-Crime does not
# cover - smoke, weapons, a person collapsing, stampede, flood, collapse - and
# gives a specific label instead of the generic "Anomaly".
#
# Each category has several text prompts. For a frame, CLIP compares the image
# with every prompt (normal and emergency together); the softmax probabilities
# of a category's prompts are summed into one score per category.
# ================================================

import cv2
import numpy as np
import torch

CLIP_MODEL      = "ViT-B-32"
CLIP_PRETRAINED = "laion2b_s34b_b79k"
LOGIT_SCALE     = 100.0

# Prompt list. "Normal" is deliberately broad: anything ordinary a camera sees.
CATEGORIES = {
    "Normal": [
        "a cctv image of people walking normally",
        "a security camera view of an empty street",
        "a cctv image of cars driving on a road",
        "a cctv image of traffic at an intersection",
        "a cctv image of customers shopping in a store",
        "a cctv image of a cashier at a checkout counter",
        "a cctv image of people working in an office",
        "a cctv image of a parking lot with parked cars",
        "a cctv image of a calm crowded market",
        "a cctv image of people standing and talking",
        "a cctv image of an empty room",
        "a security camera view of a house entrance",
        "a night time security camera view",
        "a cctv image of people sitting",
        "a news presenter in a television studio",
        "a screen with text and a logo",
        "a cctv image of a person riding a motorcycle on a road",
        "a cctv image of people exercising in a gym",
        "a cctv image of cars parked along a street",
        "a security camera view of a parking lot",
        "a cctv image of a residential street with trees and parked cars",
        "a cctv image of a car parked next to a tree",
        "a cctv image of a crowd of people walking",
        "a cctv image of people queueing",
    ],
    "Fire": [
        "a cctv image of a fire with flames",
        "a cctv image of a building on fire",
        "a cctv image of a car on fire",
        "a cctv image of thick smoke filling a room",
        "a cctv image of black smoke rising from a fire",
    ],
    "Explosion": [
        "a cctv image of an explosion",
        "a cctv image of a bright blast and debris flying",
        "a cctv image of a gas cylinder explosion",
    ],
    "RoadAccidents": [
        "a cctv image of a road accident",
        "a cctv image of a car crash",
        "a cctv image of a motorcycle crashing into a car",
        "a cctv image of a person lying on the road after an accident",
        "a cctv image of a damaged overturned vehicle",
    ],
    "Fight": [
        "a cctv image of people fighting",
        "a cctv image of a man punching another man",
        "a cctv image of a violent brawl",
        "a cctv image of a person being attacked and beaten",
    ],
    "Weapon": [
        "a cctv image of a person pointing a gun",
        "a cctv image of an armed robbery",
        "a cctv image of a person holding a knife threatening someone",
        "a cctv image of a masked robber with a weapon",
    ],
    "MedicalEmergency": [
        "a cctv image of a person collapsing to the ground",
        "a cctv image of an unconscious person lying on the floor",
        "a cctv image of a person fainting",
        "a cctv image of an old person falling down",
        "a cctv image of people helping a person who collapsed",
    ],
    "Stampede": [
        "a cctv image of a stampede in a dense crowd",
        "a cctv image of a crowd crush with people pushing and falling",
        "a cctv image of a huge crowd surging through an entrance",
    ],
    "Flood": [
        "a cctv image of flood water rushing in",
        "a cctv image of a flooded street",
    ],
    "Vandalism": [
        "a cctv image of a person smashing a car",
        "a cctv image of a person breaking a window",
        "a cctv image of people vandalising property",
    ],
    "Collapse": [
        "a cctv image of a building collapsing",
        "a cctv image of a collapsed structure with dust and rubble",
    ],
}
CATEGORY_NAMES = list(CATEGORIES)


class SceneClassifier:
    """CLIP image encoder + pre-computed text embeddings for every prompt."""
    def __init__(self, device="cpu"):
        import open_clip
        self.device = device
        self.model, _, _ = open_clip.create_model_and_transforms(CLIP_MODEL, pretrained=CLIP_PRETRAINED)
        self.model.eval().to(device)
        self.mean = torch.tensor([0.48145466, 0.4578275, 0.40821073]).view(1, 3, 1, 1)
        self.std  = torch.tensor([0.26862954, 0.26130258, 0.27577711]).view(1, 3, 1, 1)
        tok = open_clip.get_tokenizer(CLIP_MODEL)
        prompts, owner = [], []
        for ci, (name, ps) in enumerate(CATEGORIES.items()):
            prompts += ps
            owner += [ci] * len(ps)
        with torch.no_grad():
            t = self.model.encode_text(tok(prompts).to(device)).float()
        self.text = (t / t.norm(dim=-1, keepdim=True)).cpu().numpy()     # (P, 512)
        self.owner = np.array(owner)                                       # prompt -> category

    def embed(self, frames_bgr):
        """Whole frame resized to 224x224 (no centre crop, so events at the edges stay
        in view). Returns L2-normalised (N, 512) embeddings."""
        if isinstance(frames_bgr, np.ndarray):
            frames_bgr = [frames_bgr]
        x = np.stack([cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2RGB), (224, 224),
                                 interpolation=cv2.INTER_AREA) for f in frames_bgr])
        x = torch.from_numpy(x).permute(0, 3, 1, 2).float() / 255.0
        x = (x - self.mean) / self.std
        with torch.no_grad():
            e = self.model.encode_image(x.to(self.device)).float()
        return (e / e.norm(dim=-1, keepdim=True)).cpu().numpy()

    def category_probs(self, emb):
        """emb (N, 512) -> (N, n_categories) probabilities summing to 1 per row."""
        logits = LOGIT_SCALE * emb @ self.text.T
        logits -= logits.max(1, keepdims=True)
        p = np.exp(logits)
        p /= p.sum(1, keepdims=True)
        out = np.zeros((len(emb), len(CATEGORY_NAMES)), dtype=np.float32)
        for ci in range(len(CATEGORY_NAMES)):
            out[:, ci] = p[:, self.owner == ci].sum(1)
        return out
