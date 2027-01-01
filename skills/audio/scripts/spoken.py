"""Writes down which words are spoken in a recording, and how sure it is of them: before a street, a crowd or playing
children come into a film, and to check a narration against its text.

A swear word, a brand name or a foreign loudspeaker in the background is heard by the viewers, not by an agent.

    python kit.py run spoken FILE_OR_FOLDER [...] [--all]
        for every 30 s: the words, and how sure (0 = quite, below -.8 = guessing). --all: also what it probably invented
    python kit.py run spoken test
        noise alone, and a sentence of the computer's own voice in noise

Whisper large v3 turbo on the processor, 8-bit numbers, about 4 GB of main memory; 15 to 20 s for 30 s of sound beside a
render. On Windows it starts only with 14 GB of memory that can still be promised, and waits below 8, so that it does
not bring down a render; SPOKEN_NEEDS=10 (an environment variable) changes the 14.

READ IT WITH CARE. Where only noise is, Whisper invents short polite sentences ("Thank you.", "Thanks for watching!")
and repeats itself; such lines are marked "invented?". A real line has sure > -0.6 and makes sense in its place.
Whisper's own number for "nobody speaks" is of no use: this model says 0 for applause, rain and a clock.

HOW QUIET (measured with a narrator in a street): as loud as the street every word right, 10 dB below 88 % of the words,
20 dB below nothing is noticed any more.

Tried and thrown away: Whisper as an ear for noises ("This is a sound of a door"). On 29 known recordings with 144
descriptions it was right 6 times at best. For that one needs a model made for sounds.
"""

# kit: runs=voice needs=whisper-turbo card=no test=self:test slow=120s from=whisper

import sys, os, glob, time, re, warnings, logging

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

os.environ.setdefault('CUDA_VISIBLE_DEVICES', '-1')
warnings.filterwarnings('ignore')
logging.disable(logging.WARNING)
import numpy as np, soundfile as sf, torch
POLITE = re.compile(
    r'^\W*(thank(s| you)[^.!?]*|you|bye[ -]?bye|bye|okay|oh|so|the|subtitles?.*|.*amara\.org.*|.*subscribe.*|\W*)\W*$',
    re.I)


def left():
    """GB of main memory that Windows can still promise (commit): when it runs out, programs die, also other ones"""
    if os.name != 'nt':
        return 1e9
    import ctypes

    class M(ctypes.Structure):
        _fields_ = [('n', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in 'abcdefg']
    m = M()
    m.n = ctypes.sizeof(M)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.d / 2 ** 30


def wait(need, why):
    if left() < need:
        print('waiting: %.0f GB of main memory free, %d wanted %s' % (left(), need, why), file=sys.stderr, flush=True)
        while left() < need:
            time.sleep(15)


class Spoken:
    def __init__(s, threads=4, **config):
        """the large layers in 8 bits, read one after the other: nine times as fast as with full numbers"""
        wait(float(os.environ.get('SPOKEN_NEEDS', 14)), 'to begin')
        from transformers import WhisperForConditionalGeneration, WhisperProcessor, WhisperConfig, GenerationConfig
        from safetensors import safe_open
        W = moviekit.store('whisper-turbo')
        torch.set_num_threads(threads)
        s.pr = WhisperProcessor.from_pretrained(W)
        s.t = s.pr.tokenizer
        f = safe_open(os.path.join(W, 'model.safetensors'), 'pt')
        have = set(f.keys())
        with torch.device('meta'):
            s.m = WhisperForConditionalGeneration(WhisperConfig.from_pretrained(W, **config)).eval()

        def fill(y, where):
            for n, _ in list(y.named_parameters()):
                k = where + '.' + n
                if k in have:
                    o = y.get_submodule(n.rpartition('.')[0])
                    setattr(o, n.rpartition('.')[2], torch.nn.Parameter(f.get_tensor(k).float(), requires_grad=False))
            return y
        for w, part in (('model.encoder', s.m.model.encoder), ('model.decoder', s.m.model.decoder)):
            for i in range(len(part.layers)):
                part.layers[i] = torch.ao.quantization.quantize_dynamic(fill(part.layers[i], '%s.layers.%d' % (w, i)),
                    {torch.nn.Linear}, dtype=torch.qint8)
            for n in ('conv1', 'conv2', 'embed_positions', 'embed_tokens', 'layer_norm'):
                if hasattr(part, n):
                    fill(getattr(part, n), w + '.' + n)
        s.m.proj_out.weight = s.m.model.decoder.embed_tokens.weight
        s.m.generation_config = GenerationConfig.from_pretrained(W)
        assert not [n for n, q in s.m.named_parameters() if q.is_meta]

    @torch.inference_mode()
    def words(s, x, sr):
        """[(from second, sureness of the words, words)] for every 30 s of the sound"""
        import librosa
        from transformers.modeling_outputs import BaseModelOutput
        x = np.nan_to_num(x)
        x = x.mean(1) if x.ndim > 1 else x
        x = librosa.resample(x.astype(np.float32), orig_sr=sr, target_sr=16000) if sr != 16000 else x
        out = []
        for a in range(0, max(1, len(x) - 8000), 30 * 16000):
            wait(8, 'to go on')
            y = x[a:a + 30 * 16000]
            y = np.clip(y / (np.sqrt(np.mean(np.sort(y ** 2)[-max(1, len(y) // 5):])) + 1e-9) * .1, -1, 1)
            e = s.m.model.encoder(s.pr(y, sampling_rate=16000, return_tensors='pt').input_features).last_hidden_state
            g = s.m.generate(encoder_outputs=BaseModelOutput(last_hidden_state=e), task='transcribe',
                max_new_tokens=100, num_beams=1, return_dict_in_generate=True, output_scores=True)
            t = s.pr.batch_decode(g.sequences, skip_special_tokens=True)[0].strip()
            o = s.m.compute_transition_scores(g.sequences, g.scores, normalize_logits=True)[0]
            o = o[torch.isfinite(o)]
            out.append((a / 16000, float(o.mean()) if len(o) else -9., t))
        return out


def invented(o, t):
    w = t.lower().split()
    return bool(o < -.8 or POLITE.match(t) or (len(w) > 8 and len(set(w)) < .35 * len(w)))


def test(s):
    """noise alone; a known sentence as loud as noise, and 10 dB below it"""
    import librosa
    import scratch_voice
    r = np.random.default_rng(2)
    a = s.words(r.normal(size=16000 * 8) * .02, 16000)[0]
    ok = [('noise alone: nobody speaks ("%s")' % a[2], invented(*a[1:]))]
    if scratch_voice.voices():
        text = 'The old wooden door opens slowly, and the morning light falls on the kitchen floor.'
        p = moviekit.temp('test_spoken_%d' % os.getpid()) + '/a.wav'
        scratch_voice.speak(text, p)
        x, sr = sf.read(p)
        os.remove(p)
        os.rmdir(os.path.dirname(p))
        x = librosa.resample(x, orig_sr=sr, target_sr=16000)
        # noise like a far street: weaker upwards
        n = np.cumsum(r.normal(size=len(x) + 16000))
        n = (n - np.convolve(n, np.ones(200) / 200, 'same'))[8000:8000 + len(x)]
        loud = lambda z: np.sqrt(np.mean(np.sort(z ** 2)[-len(z) // 4:]))
        true = set(re.findall(r'[a-z]{4,}', text.lower()))
        for d, least in ((None, .9), (0, .7), (10, .4)):
            y = x if d is None else n / loud(n) + x / loud(x) * 10 ** (-d / 20)
            b = s.words(y, 16000)[0]
            share = len(true & set(re.findall(r'[a-z]{4,}', b[2].lower()))) / len(true)
            how = 'alone' if d is None else '%d dB below the noise' % d
            ok.append(('a voice %s: %.0f %% of its words, at least %.0f' % (how, 100 * share, 100 * least),
                    share >= least and not invented(*b[1:])))
    [print('TEST', 'ok ' if q else 'BAD', w) for w, q in ok]
    bad = [w for w, q in ok if not q]
    print('ALL RIGHT' if not bad else 'WRONG: ' + '; '.join(bad))
    sys.exit(bool(bad))


if __name__ == '__main__':
    A = [a for a in sys.argv[1:] if a != '--all']
    if not A:
        sys.exit(__doc__)
    P = []
    for p in A:
        P += sorted(q for q in glob.glob(glob.escape(p) + '/**/*',
                recursive=True)
            if q.lower().endswith(('.wav', '.aif', '.aiff', '.flac', '.ogg', '.mp3'))) if os.path.isdir(p) else [p]
    s = Spoken()
    if A[0] == 'test':
        test(s)
    for p in P:
        for a, o, t in s.words(*sf.read(p, dtype='float32', always_2d=True)):
            q = invented(o, t)
            if '--all' in sys.argv or not q:
                print('%-40s from %3d s  sure %5.2f  %s%s' % (os.path.basename(p)[:40], a, o,
                        'invented? ' if q else '', t[:220]), flush=True)
    print('done, %d files' % len(P))
