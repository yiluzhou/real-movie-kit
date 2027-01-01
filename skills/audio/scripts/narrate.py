"""Records the narration of a whole film with ONE narrator (Qwen3-TTS): every line goes on from the same reference
recording.

Why: a voice that is only described in words is invented anew for every take. Measured on one film, such lines differed
by 5.7 half tones and were heard as different women in different scenes. Here every line is spoken as the continuation
of the reference, so voice, room and microphone stay the same; directions in plain words change only the manner.

    python kit.py run narrate JOBS.json --check          no card: what would be spoken, how long about, what is wrong
    python kit.py run narrate JOBS.json                  writes OUT/ID.wav (24 kHz); finished ones are skipped

    JOBS.json: {"ref": "voice/calm_1.wav", "ref_text": "its exact words", "out": "takes", "jobs": [
                 {"id": "s01_1", "text": "Every living thing carries the same signal.", "how": "Calm and slow, like the
                  first words in a silent room."}, ...]}
    and if wanted: "model": "VoiceDesign" (directions work) or "Base" (copies the voice closely, no directions);
    "batch": 8, "seed": 1, "language": "English", "cap_gb": 7 (never more card memory than this; a group that does not
    fit is halved), "kw": {"max_new_tokens": 420}; a job may have its own "ref" and "ref_text" (a brisker recording
    of the same narrator for lively lines)

ORDER: narrate_audition (the user chooses a voice) -> this, 3 to 5 takes of every line (id s01_1, s01_2 ...) ->
same_voice (is it one person?) -> spoken (every word right?) -> choose, cut in the silences, place. Guide:
references/narration.md.

WHOSE VOICE. A reference made by narrate_audition is an invented person. Any other recording needs "consent": "who
agreed, when, to what" in JOBS.json, otherwise nothing is spoken. Voices of real people are not copied without their
written yes.

Needs an NVIDIA card (7 GB are enough). Honest note: our first version recorded whole films; this tidied one asks the
model for the same things, but was only tested against a stand-in, without a card. Begin with one line.
"""

# kit: runs=voice needs=qwen3-tts-voicedesign card=yes test=test_narrate from=qwen3-tts

import json
import os
import re
import sys
import time

import numpy as np
import soundfile as sf

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

SR = 24000
MODEL = {"VoiceDesign": "qwen3-tts-voicedesign", "Base": "qwen3-tts-base"}
PACE = 3.7  # syllables a second of a calm narrator: awe 3.0, calm 3.4, telling 3.9, tense 4.5


def syllables(text):
    """about"""
    n = 0
    for w in re.findall(r"[a-z0-9']+", text.lower()):
        k = len(re.findall(r"[aeiouy]+", w))
        n += max(1, k - (w.endswith("e") and k > 1))
    return n


def consent(ref, J):
    """an invented voice, or a person who agreed? Otherwise nothing is spoken"""
    note = os.path.splitext(ref)[0] + ".json"
    if os.path.exists(note):
        with open(note, encoding="utf-8") as f:
            if json.load(f).get("invented"):
                return True
    return len(str(J.get("consent", "")).strip()) >= 10


def check(J):
    """(what is wrong, seconds of speech to expect)"""
    wrong, seen = [], set()
    if J.get("model", "VoiceDesign") not in MODEL:
        wrong.append('"model" is VoiceDesign or Base, not %s' % J["model"])
    for j in J["jobs"]:
        name, ref = j.get("id", "?"), j.get("ref") or J.get("ref")
        if name in seen or not re.fullmatch(r"[\w.-]+", name):
            wrong.append("%s: an id is a file name and stands only once" % name)
        seen.add(name)
        if not j.get("text", "").strip():
            wrong.append("%s: no text" % name)
        if syllables(j.get("text", "")) > 120:
            wrong.append("%s: more than half a minute in one breath; divide it" % name)
        if not ref or not os.path.exists(ref):
            wrong.append("%s: no reference recording (%s)" % (name, ref))
        elif not (j.get("ref_text") or J.get("ref_text")):
            wrong.append("%s: ref_text is missing, the exact words of the reference" % name)
        elif not consent(ref, J):
            wrong.append('%s: whose voice is %s? It was not made by narrate_audition. With the written yes of the '
                         'person: "consent": "who, when, to what"' % (name, ref))
        if J.get("model") == "Base" and j.get("how"):
            wrong.append("%s: Base does not follow directions (how)" % name)
    return sorted(set(wrong), key=wrong.index), sum(syllables(j.get("text", "")) for j in J["jobs"]) / PACE


def missing(J):
    """the jobs that are not done yet, short ones first, so that a group has lines of equal length"""
    L = [j for j in J["jobs"] if not os.path.exists("%s/%s.wav" % (J["out"], j["id"]))]
    return sorted(L, key=lambda j: len(j["text"]))


def groups(todo, batch, speak, torch):
    """speaks group after group; one that does not fit into the card's memory is halved. Gives the seconds of speech"""
    i, done, t0 = 0, 0.0, time.time()
    while i < len(todo):
        b = todo[i:i + batch]
        try:
            done += speak(b, i)
        except torch.cuda.OutOfMemoryError:
            if len(b) == 1:
                raise
            torch.cuda.empty_cache()
            batch = max(1, len(b) // 2)
            print("too little card memory for %d at once: now %d" % (len(b), batch), flush=True)
            continue
        torch.cuda.empty_cache()
        free = torch.cuda.mem_get_info()[0] / 1e9
        if free < 1.5:
            print("WARNING: only %.1f GB free on the whole card, everything may crawl" % free, flush=True)
        i += len(b)
        print("%d of %d, %.0f s of speech after %.0f s, card at most %.1f GB" % (
            i, len(todo), done, time.time() - t0, torch.cuda.max_memory_allocated() / 1e9), flush=True)
    return done


def model(kind, cap):
    """(torch, the loaded model). Nothing is asked of the net"""
    os.environ["HF_HUB_OFFLINE"] = os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    folder = moviekit.store(MODEL[kind])
    import torch
    if not torch.cuda.is_available():
        raise SystemExit("no NVIDIA card to be seen: the narrator needs one. --check works without")
    whole = torch.cuda.get_device_properties(0).total_memory
    torch.cuda.set_per_process_memory_fraction(min(1.0, cap * 1e9 / whole))
    from qwen_tts import Qwen3TTSModel
    t0 = time.time()
    m = Qwen3TTSModel.from_pretrained(folder, device_map="cuda:0", dtype=torch.bfloat16, attn_implementation="sdpa")
    print("model ready after %.0f s" % (time.time() - t0), flush=True)
    return torch, m


def own_part(x, ref, whole):
    """the sound of reference and line together -> only the line; ref, whole: lengths in steps of the model"""
    return x[int(ref / whole * len(x)):]


def record(J, torch, m):
    core, base, refs = m.model, J.get("model") == "Base", {}
    lang = J.get("language", "English")

    def ref(f):
        """the reference as the model stores sound, and (Base only) its voice print"""
        if f not in refs:
            x, sr = sf.read(f, dtype="float32")
            x = x.mean(1) if x.ndim > 1 else x
            if sr != SR:
                import librosa
                x = librosa.resample(x, orig_sr=sr, target_sr=SR)
            refs[f] = (core.speech_tokenizer.encode([x], sr=SR).audio_codes[0],
                       core.extract_speaker_embedding(audio=x, sr=SR) if base else None)
        return refs[f]

    if not base:
        # the directed model has no place for a voice print; it hears the voice in the recording itself
        core.generate_speaker_prompt = lambda p: [None] * len(p["ref_code"])

    @torch.inference_mode()
    def speak(b, i):
        torch.manual_seed(J.get("seed", 1) + i)
        n = len(b)
        R = [ref(j.get("ref") or J["ref"]) for j in b]
        words = lambda text: m._tokenize_texts([text])[0]
        ids = m._tokenize_texts([m._build_assistant_text(j["text"]) for j in b])
        how = [words(m._build_instruct_text(j["how"])) if j.get("how") else None for j in b]
        said = [words(m._build_ref_text(j.get("ref_text") or J["ref_text"])) for j in b]
        voice = dict(ref_code=[r[0] for r in R], ref_spk_embedding=[r[1] for r in R], x_vector_only_mode=[False] * n,
                     icl_mode=[True] * n)
        codes, _ = core.generate(input_ids=ids, instruct_ids=how, ref_ids=said, voice_clone_prompt=voice,
                                 languages=[lang] * n, non_streaming_mode=J.get("whole_text", True),
                                 **m._merge_generate_kwargs(**J.get("kw", {})))
        s = 0.0
        for j, (r, _), q in zip(b, R, codes):
            # one by one: a whole group at once needs three times the card memory
            full = torch.cat([r.to(q.device), q], 0)
            w, sr = core.speech_tokenizer.decode([{"audio_codes": full}])
            x = own_part(np.asarray(w[0], np.float32), len(r), len(full))
            sf.write("%s/%s.wav" % (J["out"], j["id"]), x, sr)
            s += len(x) / sr
        return s

    return groups(missing(J), J.get("batch", 8), speak, torch)


def main():
    a = [q for q in sys.argv[1:] if not q.startswith("--")]
    if not a:
        sys.exit(__doc__)
    with open(a[0], encoding="utf-8") as f:
        J = json.load(f)
    wrong, sec = check(J)
    print("%d lines, %d still to speak, about %.0f s of speech without pauses" % (len(J["jobs"]), len(missing(J)), sec))
    if wrong:
        sys.exit("FIRST CORRECT:\n  " + "\n  ".join(wrong))
    if "--check" in sys.argv:
        return print("nothing wrong")
    os.makedirs(J["out"], exist_ok=True)
    sec = record(J, *model(J.get("model", "VoiceDesign"), J.get("cap_gb", 7)))
    print("DONE: %.0f s of speech in %s" % (sec, J["out"]))


if __name__ == "__main__":
    main()
