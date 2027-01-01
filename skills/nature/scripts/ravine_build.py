"""Builds the rainforest gorge once, as a page that ravine_film films and as a program that grows it for Blender.

    python kit.py run ravine_build page                 3 minutes the first time, 1 GB of temporary files
    python kit.py run ravine_build export               1 minute
    python kit.py run ravine_build grow FOLDER          runs that program: 28 s, one thread, 2.5 GB of memory; writes
                                                        1.9 GB (64 million triangles, 3.9 million moss shoots), to be
                                                        thrown away after the film

    --jobs 4       how many processor threads Rust may use (6)
    --offline      use only Rust packages that are on this computer already

The original (Ravine by Diffusion Studio, MIT) is not changed: a copy of its source is built, for the page with one
small addition, place(), which puts the camera anywhere without a cut. Needs Rust (python kit.py get cargo says how);
it fetches the packages named in the original's Cargo.lock and wasm-bindgen 0.2.129. Results lie in
moviekit.made("ravine").
"""

# kit: runs=python needs=ravine,cargo card=no from=ravine

import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "lib"))
import moviekit

BINDGEN = "0.2.129"
EXE = ".exe" if os.name == "nt" else ""
MADE = moviekit.made("ravine")
OURS = moviekit.skill("nature", "scripts")
A = sys.argv[1:]
JOBS = A[A.index("--jobs") + 1] if "--jobs" in A else "6"
OFFLINE = ["--offline"] if "--offline" in A else []
PLACE = """        #[cfg(feature = "probes")]
        pub fn place(&mut self, p: &[f32]) {
            self.camera.eye = v(p[0], p[1], p[2]);
            self.camera.yaw = p[3];
            self.camera.pitch = p[4];
            self.camera.velocity = V::ZERO;
        }
"""


def run(*c):
    print(">", " ".join(c), flush=True)
    e = moviekit.child_env(CARGO_BUILD_JOBS=JOBS)
    if subprocess.run(c, env=e).returncode:
        sys.exit("this step failed; read its words above")


def copy(names, to):
    src = moviekit.store("ravine")
    shutil.rmtree(to, ignore_errors=True)
    os.makedirs(to)
    for n in names:
        (shutil.copytree if os.path.isdir(src + "/" + n) else shutil.copyfile)(src + "/" + n, to + "/" + n)


def bindgen():
    """the program that makes a browser package; exactly the version the original was written with"""
    for p in (moviekit.tool("wasm-bindgen", must=False), MADE + "/bin/wasm-bindgen" + EXE):
        if p and os.path.exists(p) and BINDGEN in subprocess.run([p, "--version"], capture_output=True, text=True).stdout:
            return p
    run(moviekit.tool("cargo"), "install", "wasm-bindgen-cli", "--version", BINDGEN, "--locked", "--root", MADE,
        "--target-dir", moviekit.temp("ravine", "bindgen"), *OFFLINE)
    return MADE + "/bin/wasm-bindgen" + EXE


def page():
    b, t = bindgen(), moviekit.temp("ravine") + "/page_source"
    copy(["src", "shaders", "Cargo.toml", "Cargo.lock", "LICENSE"], t)
    p = t + "/src/lib.rs"
    s = open(p, encoding="utf-8").read().replace("\r\n", "\n")
    a = '        #[cfg(feature = "probes")]\n        pub fn pose('
    if s.count(a) != 1:
        sys.exit("the original has changed: look for pose() in " + p)
    open(p, "w", encoding="utf-8", newline="\n").write(s.replace(a, PLACE + a))
    out = moviekit.temp("ravine", "target")
    run(moviekit.tool("cargo"), "build", "--manifest-path", t + "/Cargo.toml", "--target-dir", out, "--release", "--target",
        "wasm32-unknown-unknown", "--features", "probes", *OFFLINE)
    run(b, out + "/wasm32-unknown-unknown/release/ravine.wasm", "--target", "web", "--out-dir", MADE + "/page/pkg")
    print("built:", MADE + "/page/pkg     next: python kit.py run ravine_film SHOT.json OUT.mp4")


def export():
    t = moviekit.temp("ravine") + "/export_source"
    copy(["src"], t)
    for n in ("lib.rs", "render.rs", "tests.rs"):
        os.remove(t + "/src/" + n)
    shutil.rmtree(t + "/src/render")
    shutil.copyfile(OURS + "/ravine_export/main.rs", t + "/src/main.rs")
    for n in ("Cargo.toml", "Cargo.lock"):
        shutil.copyfile(OURS + "/ravine_export/" + n, t + "/" + n)
    out = moviekit.temp("ravine", "target_export")
    run(moviekit.tool("cargo"), "build", "--manifest-path", t + "/Cargo.toml", "--target-dir", out, "--release", *OFFLINE)
    shutil.copy2(out + "/release/ravine_export" + EXE, MADE + "/ravine_export" + EXE)
    print("built:", MADE + "/ravine_export" + EXE, "    next: python kit.py run ravine_build grow FOLDER")


if A[:1] == ["page"]:
    page()
elif A[:1] == ["export"]:
    export()
elif A[:1] == ["grow"] and len(A) > 1:
    if not os.path.exists(MADE + "/ravine_export" + EXE):
        sys.exit("build it first: python kit.py run ravine_build export")
    run(MADE + "/ravine_export" + EXE, os.path.abspath(A[1]))
else:
    sys.exit(__doc__)
