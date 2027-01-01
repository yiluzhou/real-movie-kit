"""Do narrate and narrate_audition do everything right that is not done by the model itself? With a stand-in for it.

    python kit.py test test_narrate                5 s, no card, nothing big; must end with ALL RIGHT

Where the environment "voice" is there, it also looks whether the real package has the functions that the tools call.
"""


# kit: runs=python

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

import narrate
import narrate_audition
import numpy as np
import soundfile as sf

bad, D, STEP = [], moviekit.temp("test_narrate_%d" % os.getpid()) + "/", 1920  # the model counts in steps of 1920 samples


def ok(name, good, what=""):
    print("TEST", "ok " if good else "BAD", name, "" if good else what)
    good or bad.append(name)


class Codes(list):
    """stands for a row of steps on the card"""
    device = "cuda"

    def to(self, d):
        return self


class Full(RuntimeError):
    pass


SEEDS, SIZES, SAID = [], [], []
torch = types.SimpleNamespace(
    inference_mode=lambda: (lambda f: f), manual_seed=SEEDS.append, cat=lambda q, d: Codes(q[0] + q[1]),
    cuda=types.SimpleNamespace(OutOfMemoryError=Full, empty_cache=lambda: None, mem_get_info=lambda: (9e9, 24e9),
                               max_memory_allocated=lambda: 5e9))


class Core:
    """answers every line with as many steps as it has letters; each step sounds like its number"""
    speech_tokenizer = types.SimpleNamespace(
        encode=lambda x, sr: types.SimpleNamespace(audio_codes=[Codes([.5] * (len(x[0]) // STEP))]),
        decode=lambda q: ([np.repeat(np.array(q[0]["audio_codes"], np.float32), STEP)], narrate.SR))

    def generate(self, input_ids, instruct_ids, ref_ids, voice_clone_prompt, languages, **k):
        SIZES.append(len(input_ids))
        if len(input_ids) > 2:
            raise Full()
        SAID.extend(zip(input_ids, instruct_ids, ref_ids, languages))
        return [Codes([.1] * len(q)) for q in input_ids], None


class Model:
    model = Core()
    _tokenize_texts = staticmethod(list)
    _build_assistant_text = _build_instruct_text = _build_ref_text = staticmethod(lambda q: q)
    _merge_generate_kwargs = staticmethod(lambda **k: k)

    def generate_voice_design(self, text, language, instruct, **k):
        return [np.full(narrate.SR, .1, np.float32) for _ in text], narrate.SR


quiet = contextlib.redirect_stdout(io.StringIO())
C = dict(out=D + "cast", takes=2, text="Every living thing you have ever seen carries the same quiet signal inside its cells. "
         "This is the story of how it works.", voices=dict(
             calm="A female narrator in her forties, low, warm and clear voice.", lively="A male professor, quick, bright and warm."))
os.makedirs(C["out"])
ok("audition: a fine cast passes", narrate_audition.check(C) == [], narrate_audition.check(C))
ok("audition: a real person is refused", "real person" in "".join(narrate_audition.check(dict(C, voices=dict(
    a="A deep slow male voice that sounds like Somebody Famous in films")))))
with quiet:
    narrate_audition.record(C, torch, Model())
note = json.load(open(D + "cast/calm_2.json", encoding="utf-8"))
ok("audition: four takes, each with its note",
    len(os.listdir(D + "cast")) == 8 and note["invented"] and note["text"] == C["text"])

J = dict(ref=D + "cast/calm_2.wav", ref_text=C["text"], out=D + "takes", jobs=[
    dict(id="a_1", text="A rather long line that is spoken last of all.", how="slowly"), dict(id="b_1", text="Short."),
    dict(id="c_1", text="A middling line."), dict(id="d_1", text="This one exists.")])
os.makedirs(J["out"])
sf.write(J["out"] + "/d_1.wav", np.zeros(100), narrate.SR)
wrong, sec = narrate.check(J)
ok("narrate: a good list passes, with its length", not wrong and 5 < sec < 9, (wrong, sec))
with quiet:
    s = narrate.record(J, torch, Model())
L = {i: sf.read("%s/%s.wav" % (J["out"], i))[0] for i in ("a_1", "b_1", "c_1")}
ok("what is there is not spoken again, short lines first", [q[0] for q in SAID] == ["Short.", "A middling line.",
                                                                                   J["jobs"][0]["text"]], SAID)
ok("a group that does not fit is halved and repeated", SIZES == [3, 1, 1, 1], SIZES)
ok("every line has its directions and the words of the reference", SAID[2][1:] == ("slowly", C["text"], "English"),
    SAID)
ok("the reference is cut off, the line is whole", all(
    len(L[j["id"]]) == len(j["text"]) * STEP and np.abs(L[j["id"]] - .1).max() < .01 for j in J["jobs"][:3]),
   {k: len(v) / STEP for k, v in L.items()})
ok("the seconds are counted", abs(s - sum(map(len, L.values())) / narrate.SR) < 1e-6)
sf.write(D + "person.wav", np.zeros(narrate.SR), narrate.SR)
ok("the voice of a person without a yes is refused",
    "whose voice" in "".join(narrate.check(dict(J, ref=D + "person.wav"))[0]))
ok("with a written yes it is taken",
    not narrate.check(dict(J, ref=D + "person.wav", consent="the user himself, 2027-01-01"))[0])
ok("faults in the list are named", len(narrate.check(dict(J, jobs=[dict(id="x", text=""), dict(id="x", text="a", ref="no.wav")]))[0]) == 3,
   narrate.check(dict(J, jobs=[dict(id="x", text=""), dict(id="x", text="a", ref="no.wav")]))[0])

py = moviekit.python("voice", must=False)
if py:
    look = """import inspect
from qwen_tts import Qwen3TTSModel as M
from qwen_tts.core.models.modeling_qwen3_tts import Qwen3TTSForConditionalGeneration as C
have = set(inspect.signature(C.generate).parameters)
assert {'input_ids', 'instruct_ids', 'ref_ids', 'voice_clone_prompt', 'languages', 'non_streaming_mode'} <= have, have
assert {'text', 'instruct', 'language'} <= set(inspect.signature(M.generate_voice_design).parameters)
assert all(hasattr(M, q) for q in ('_tokenize_texts', '_build_assistant_text', '_build_instruct_text', '_build_ref_text',
                                   '_merge_generate_kwargs', 'from_pretrained'))
assert all(hasattr(C, q) for q in ('generate_speaker_prompt', 'extract_speaker_embedding'))
print('FITS')"""
    r = subprocess.run([py, "-c", look], env=moviekit.child_env(cpu=True), capture_output=True, text=True,
        errors="replace")
    ok("the real package has the functions that are called", "FITS" in r.stdout, r.stderr[-300:])
shutil.rmtree(D)
print("ALL RIGHT" if not bad else "WRONG: " + "; ".join(bad))
sys.exit(bool(bad))
