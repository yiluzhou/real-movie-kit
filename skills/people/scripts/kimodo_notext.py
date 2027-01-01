"""Makes new human movements with NVIDIA's Kimodo without its locked text part (Meta's Llama 3).

    python kit.py run kimodo_notext --path "0,0 0,3 1.5,5" --seconds 5 --samples 6 --out OUT/walk
                              ground points in metres: x = to the person's left, z = ahead; a smooth path, walking pace
    python kit.py run kimodo_notext --constraints POSES.json --seconds 6 --samples 6 --out OUT/sit
                              Kimodo's own format (paths, whole poses, hands, feet); keyposes.py makes such files
    python kit.py run kimodo_notext --selftest        made-up numbers instead of the trained file: does all of it run?

It writes OUT.npz (Kimodo's own format) and OUT.bvh (77 joints, centimetres, 30 a second), which moves.made and
soma_to_kit read. Easier for most wishes: movements.py makes several versions, measures, ranks and draws them.

    --samples 6    so many versions; look at all, keep the best          --seed 0     other numbers, other versions
    --steps 100    50 are as good and take half the time                 --weight 2 2     guidance: text, constraints
    --raw          without Kimodo's own correction of feet and hands. That is a C++ part which has to be compiled
                   (folder MotionCorrection of its repository); where it is missing it is left out by itself. moves.py
                   pins the feet anyway; the hands then miss their points by 6 to 10 cm instead of 2 to 4 (two versions
                   of open_gate), and moves.grip has to pull more
    --prompt "..." only with --qwen FOLDER, a small text encoder made by others. Not tried, its licence is unclear

Time: 2 to 5 s a version on an RTX 3090 with less than 3 GB; on the processor (--steps 50, 5 threads) 1 minute for 6 s
of movement, 1.7 minutes for 10 s. At most 10 s in one piece. It never downloads: a missing file is an error.

Why this works (read in the code of github.com/nv-tlabs/kimodo, e1c219c): load_model(..., text_encoder=X) takes a ready
encoder and then never builds Llama (kimodo/model/load_model.py:114, 187-209); an empty prompt is foreseen, its feature
is set to zero (kimodo_model.py:591-599), and the guidance itself runs a branch "constraints only" with that zero
(cfg.py:94-124). NVIDIA's own test has a column "Without text": it hits poses and paths as exactly as with text. So a
stand-in that returns zeros replaces 16 GB. What is lost is the word: the model picks an action that fits the path and
the poses. Hence: give it poses (sit, reach, crouch) and the path.
"""

# kit: runs=kimodo needs=kimodo,kimodo-weights card=optional test=self:--selftest slow=40s from=kimodo

import argparse
import importlib.util
import json
import math
import os
import sys
import time
import types
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

os.environ.setdefault("HF_HUB_OFFLINE", "1")  # never fetch anything by itself
MODEL = "Kimodo-SOMA-RP-v1.2"
WEIGHTS = moviekit.store("kimodo-weights", must=False)
sys.path.insert(1, moviekit.store("kimodo", must=False))  # NVIDIA's repository

# Kimodo imports its Llama wrapper at start (kimodo/model/__init__.py:7), which wants transformers 5.1 and peft.
# An empty module in its place keeps both out.
if "kimodo.model.llm2vec" not in sys.modules:
    _stub = types.ModuleType("kimodo.model.llm2vec")
    _stub.LLM2VecEncoder = None
    sys.modules["kimodo.model.llm2vec"] = _stub

import numpy as np  # noqa: E402
import torch  # noqa: E402


class NoText:
    """Stands in for kimodo.model.LLM2VecEncoder: same call, same shapes, only zeros."""

    llm_dim = 4096  # config.yaml of the weights: llm_shape [1, 4096]

    def __call__(self, texts):
        one = isinstance(texts, str)
        texts = [texts] if one else list(texts)
        if any(t.strip() for t in texts):
            raise SystemExit("This way knows no words. Leave the prompt empty, or use --qwen.")
        feat = torch.zeros(len(texts), 1, self.llm_dim)
        return (feat[0], 1) if one else (feat, [1] * len(texts))

    def to(self, *a, **k):
        return self

    def eval(self):
        return self


def path_constraint(points, seconds, fps=30, ease=0.5, heading=True):
    """A walk along ground points as Kimodo's `root2d` constraint, one entry for every picture.
    points: [(x, z), ...] metres, the first must be (0, 0) (docs/source/user_guide/constraints.md, "Canonicalization").
    ease: seconds to get going and to stop (0 = the walk is already under way at both ends).
    Returns the constraint and the first heading in radians (0 = +z). Corners are rounded, or the walk would break."""
    pts = np.asarray(points, float)
    if np.abs(pts[0]).max() > 1e-6:
        raise SystemExit("the first point must be 0,0")
    if seconds > 10:
        raise SystemExit("Kimodo makes at most 10 s in one piece")
    n = int(round(seconds * fps))
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    dense, at = [], np.r_[0, np.cumsum(seg)]
    for s in np.linspace(0, at[-1], 2000):
        i = min(np.searchsorted(at, s, "right") - 1, len(seg) - 1)
        f = (s - at[i]) / max(seg[i], 1e-9)
        dense.append(pts[i] * (1 - f) + pts[i + 1] * f)
    dense = np.array(dense)
    if len(pts) > 2:  # round the corners over 0.6 m
        k = max(3, int(0.6 / max(at[-1], 1e-6) * 2000) | 1)
        pad = np.r_[np.repeat(dense[:1], k // 2, 0), dense, np.repeat(dense[-1:], k // 2, 0)]
        dense = np.stack([np.convolve(pad[:, c], np.ones(k) / k, "valid") for c in (0, 1)], 1)
        dense -= dense[0]
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))]
    t = np.arange(n) / fps
    T = t[-1]
    v = np.clip(np.minimum(t, T - t) / ease, 0, 1) if ease > 0 else np.ones(n)
    v = v * v * (3 - 2 * v)
    s = np.r_[0, np.cumsum((v[1:] + v[:-1]) / 2)]
    s = s / s[-1] * d[-1]
    xz = np.stack([np.interp(s, d, dense[:, c]) for c in (0, 1)], 1)
    ahead = np.stack([np.interp(np.minimum(s + 0.25, d[-1]), d, dense[:, c]) for c in (0, 1)],
        1) - np.stack([np.interp(np.maximum(s - 0.25, 0), d, dense[:, c]) for c in (0, 1)], 1)
    ang = np.unwrap(np.arctan2(ahead[:, 0], ahead[:, 1]))  # 0 = +z, turning towards +x
    c = {"type": "root2d", "frame_indices": list(range(n)), "smooth_root_2d": xz.round(5).tolist()}
    if heading:
        c["global_root_heading"] = np.stack([np.cos(ang), np.sin(ang)], 1).round(5).tolist()
    speed = d[-1] / seconds
    if not 0.4 < speed < 2.0 and d[-1] > 0.5:
        print(f"note: {speed:.2f} m/s; people stroll at 1.0 and walk at 1.3 m/s")
    return c, float(ang[0])


def footfix():
    """is Kimodo's own foot correction there? It has to be compiled; without it moves.py pins the feet all the same"""
    return importlib.util.find_spec("motion_correction") is not None


def load(checkpoint_dir=None, device=None, encoder=None, random_weights=False):
    """The model with a stand-in for its text part. random_weights: the same network filled with noise (selftest)."""
    from hydra.utils import instantiate
    from omegaconf import OmegaConf
    # otherwise it asks Hugging Face
    os.environ["CHECKPOINT_DIR"] = str(checkpoint_dir or os.environ.get("CHECKPOINT_DIR") or WEIGHTS)
    device = device or ("cuda:0" if torch.cuda.is_available() else "cpu")
    if not random_weights:
        if not (Path(os.environ["CHECKPOINT_DIR"]) / MODEL / "model.safetensors").is_file():
            moviekit.store("kimodo-weights", MODEL, "model.safetensors")  # says what to fetch
        from kimodo.model.load_model import load_model
        return load_model(MODEL, device=device, text_encoder=encoder or NoText())
    folder = Path(os.environ["CHECKPOINT_DIR"]) / MODEL
    conf = OmegaConf.merge(OmegaConf.load(folder / "config.yaml"),
        {"checkpoint_dir": str(folder), "text_encoder": None})
    conf = OmegaConf.to_container(conf, resolve=True)
    conf.pop("checkpoint_dir")
    conf["denoiser"]["ckpt_path"] = None
    conf["device"] = device
    model = instantiate(OmegaConf.create(conf))
    model.text_encoder = encoder or NoText()
    return model.eval()


def generate(model, constraints, seconds, prompt="", steps=100, weight=(2.0, 2.0), heading=0.0, seed=0, clean=True):
    from kimodo.constraints import load_constraints_lst
    from kimodo.tools import seed_everything
    seed_everything(seed)
    cons = load_constraints_lst(constraints, model.skeleton) if constraints else []
    fps = int(model.fps)
    return model([prompt], [int(round(seconds * fps))], num_denoising_steps=steps, constraint_lst=cons,
                 cfg_type="separated", cfg_weight=list(weight), num_samples=1, multi_prompt=True,
                 first_heading_angle=torch.tensor([heading]), post_processing=clean and footfix(), return_numpy=True)


def save(model, out, stem):
    """OUT.npz and OUT.bvh. The BVH way is the one of kimodo/scripts/generate.py:393-420."""
    from kimodo.exports.bvh import save_motion_bvh
    from kimodo.exports.motion_io import save_kimodo_npz
    from kimodo.skeleton import global_rots_to_local_rots
    stem = Path(stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    one = {k: (v[0] if hasattr(v, "shape") and v.ndim and v.shape[0] == 1 else v) for k, v in out.items()}
    save_kimodo_npz(str(stem) + ".npz", one)
    sk = model.skeleton.somaskel77.to("cpu")
    rot = torch.from_numpy(np.asarray(one["global_rot_mats"])).float()
    pos = torch.from_numpy(np.asarray(one["posed_joints"])).float()
    save_motion_bvh(str(stem) + ".bvh", global_rots_to_local_rots(rot, sk), pos[:, sk.root_idx], skeleton=sk,
                    fps=model.fps, standard_tpose=True)
    return str(stem) + ".bvh"


def npz_to_bvh(npz, bvh):
    """A motion that Kimodo saved (.npz) -> BVH in centimetres, rest pose = T-pose. No weights needed."""
    from kimodo.exports.bvh import save_motion_bvh
    from kimodo.skeleton import global_rots_to_local_rots
    from kimodo.skeleton.registry import build_skeleton
    d = np.load(npz)
    rot, pos = torch.from_numpy(d["global_rot_mats"]).float(), torch.from_numpy(d["posed_joints"]).float()
    sk = build_skeleton(rot.shape[1])  # 77, or 30 in the examples that ship with the repository
    Path(bvh).parent.mkdir(parents=True, exist_ok=True)
    save_motion_bvh(str(bvh), global_rots_to_local_rots(rot, sk), pos[:, sk.root_idx], skeleton=sk, fps=30,
        standard_tpose=True)
    return bvh


def selftest(ckpt, out):
    """Everything except the knowledge: the real network (283 million numbers, made up), the stand-in for the
    text, a path,
    the sampler, the foot correction and both files. The motion is nonsense; that it runs through is the result."""
    torch.set_num_threads(4)
    torch.manual_seed(0)
    c, h = path_constraint([(0, 0), (0, 2), (1.5, 3.5)], 4)
    assert len(c["frame_indices"]) == 120 and abs(h) < 0.05
    step = np.linalg.norm(np.diff(np.array(c["smooth_root_2d"]), axis=0), axis=1) * 30
    assert step.max() < 2.0, step.max()
    t = time.time()
    model = load(ckpt, "cpu", random_weights=True)
    n = sum(p.numel() for p in model.denoiser.parameters())
    print(f"network built in {time.time() - t:.1f} s, {n / 1e6:.0f} million numbers, no transformers loaded:",
          "transformers" not in sys.modules)
    # 1. the zero feature really is the branch the guidance uses for "constraints only"
    seen = {}
    inner = model.denoiser.model.root_model
    def look(module, args):  # returns nothing: a hook that returns something replaces the input
        seen.setdefault("text", args[2].clone())
    hook = inner.register_forward_pre_hook(look)
    done = generate(model, [c], 4, steps=1, heading=h, clean=False)  # the first step warms up
    hook.remove()
    t = time.time()
    done = generate(model, [c], 4, steps=3, heading=h, clean=False)
    dt = (time.time() - t) / 3
    assert seen["text"].shape == (3, 1, 4096) and float(seen["text"].abs().max()) == 0.0
    print(f"text reaches the network as {tuple(seen['text'].shape)}, all zero; one step on 4 threads {dt:.1f} s "
          f"(100 steps: {dt * 100 / 60:.1f} min for 4 s of motion)")
    for k, v in done.items():
        print("   ", k, getattr(v, "shape", v))
    assert done["posed_joints"].shape == (1, 120, 77, 3)
    path = save(model, done, out)
    head = open(path).read(400000)
    assert head.count("JOINT") + head.count("ROOT") == 78 and "Frames: 120" in head
    print("written", path)
    if footfix():
        done = generate(model, [c], 4, steps=1, heading=h, clean=True)
        print("foot correction (C++) ran, result finite:", bool(np.isfinite(done["posed_joints"]).all()))
    else:
        print("foot correction not built: fine, moves.py pins the feet")
    print("ALL RIGHT")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--path")
    ap.add_argument("--constraints")
    ap.add_argument("--prompt", default="")
    ap.add_argument("--qwen", help="folder with adapter.safetensors, config.json and kimodo_qwen_encoder.py")
    ap.add_argument("--seconds", type=float, default=5)
    ap.add_argument("--steps", type=int, default=100)
    ap.add_argument("--weight", type=float, nargs=2, default=(2.0, 2.0), help="guidance: text, constraints")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--samples", type=int, default=1, help="so many versions; look at all, keep the best")
    ap.add_argument("--raw", action="store_true", help="without the C++ foot correction (moves.py pins the feet anyway)")
    ap.add_argument("--checkpoints", default=os.environ.get("CHECKPOINT_DIR", WEIGHTS))
    ap.add_argument("--device")
    ap.add_argument("--out", default=moviekit.temp("motion") + "/motion")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--npz2bvh", nargs="+", help="turn saved Kimodo motions (.npz) into .bvh in the folder of --out")
    a = ap.parse_args()
    if a.selftest:
        selftest(a.checkpoints, moviekit.temp("motion") + "/selftest")
        sys.exit()
    if a.npz2bvh:
        for f in a.npz2bvh:
            name = Path(f).parent.name if Path(f).stem == "motion" else Path(f).stem
            print(npz_to_bvh(f, Path(a.out).parent / (name + ".bvh")))
        sys.exit()
    cons, heading = [], 0.0
    if a.path:
        c, heading = path_constraint([tuple(float(v) for v in p.split(",")) for p in a.path.split()], a.seconds)
        cons.append(c)
    if a.constraints:
        cons += json.load(open(a.constraints))
    if not cons and not a.prompt:
        sys.exit("say what the person shall do: --path, --constraints or --prompt with --qwen")
    enc = None
    if a.qwen:
        sys.path.insert(0, a.qwen)
        from kimodo_qwen_encoder import QwenKimodoEncoder
        enc = QwenKimodoEncoder.from_pretrained(a.qwen)
    m = load(a.checkpoints, a.device, enc)
    for i in range(a.samples):
        t0 = time.time()
        res = generate(m, cons, a.seconds, a.prompt, a.steps, a.weight, heading, a.seed + i, not a.raw)
        print(save(m, res, a.out + (f"_{i:02d}" if a.samples > 1 else "")), f"{time.time() - t0:.1f} s")
