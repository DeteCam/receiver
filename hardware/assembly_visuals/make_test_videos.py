"""Films of the bench tests, drawn like the assembly video (make_assembly_video.py) and with its tools.

  D="xvfb-run -a -s '-screen 0 1920x1080x24' python3 hardware/assembly_visuals/make_test_videos.py"
  $D first test                 the last picture of every step -> out/first_test/test_*.png
  $D first snap:AX210@3,책@9    pictures of these steps at these times
  $D first all                  the pieces that are missing, then the film.  Stopped?  The same command goes on
  $D first AX210,책             draws these steps again;  then:  $D first join
  $D switch pictures            the pictures of the written order (pictures() of the steps)
first: the test of the AX210 (first_test_steps.py); switch: that of the SP16T (switch_test_steps.py).  A third word is another
folder than out/.

The files: *_parts (shapes), *_scene (everything in its place), desk_play (plays a step), *_screens (terminal, plots and tables
over the picture), record_*_screens (what the terminal shows), *_test_steps (captions and what moves when)."""
import functools
import importlib
import os
import subprocess
import sys
import time

import make_assembly_video as film
from assembly_overlay import progress
from desk_play import pose
from scene_style import DRAW_FPS, OUT

FILMS = {"first": "first_test_steps", "switch": "switch_test_steps"}


def piece(folder, i, step):
    return os.path.join(folder, f"{i:02d}_{step['code']}.mp4")


def draw(folder, steps, which):
    snaps = {}
    if which.startswith("snap:"):
        for one in which[5:].split(","):
            code, t = one.split("@")
            snaps.setdefault(code, []).append(float(t))
    view, spent, made = None, 0.0, 0.0
    todo = [i for i, s in enumerate(steps) if (which == "all" and not os.path.exists(piece(folder, i, s))) or s["code"] in which.split(",")]
    for i, step in enumerate(steps):
        still = functools.partial(pose, step, last_view=view)
        view = step["view"]
        if i in todo:
            begun, path, n = time.time(), piece(folder, i, step), int(round(step["dur"] * DRAW_FPS))
            times, out, drawn = [k / DRAW_FPS for k in range(n)], film.encoder(path + ".part.mp4"), 0
            for t, (img, new) in zip(times, film.pictures(step, times, still)):
                out.stdin.write(progress(img.copy(), step, t, i, len(steps)).tobytes())
                drawn += new
            out.stdin.close()
            if out.wait() != 0:
                raise SystemExit(f"ffmpeg failed on {step['code']}")
            os.replace(path + ".part.mp4", path)
            spent, made = spent + time.time() - begun, made + step["dur"]
            left = sum(steps[k]["dur"] for k in todo) - made
            print(f"{time.strftime('%H:%M:%S')} {step['code']}: {n} pictures, {drawn} drawn, {time.time() - begun:.0f} s; "
                  f"about {left * spent / made / 60:.0f} min to go", flush=True)
        for t in sorted(snaps.get(step["code"], [step["dur"] - 0.01] if which == "test" else [])):
            t = min(t, step["dur"] - 0.01)
            img = next(film.pictures(step, [t], still))[0]
            progress(img, step, t, i, len(steps)).save(os.path.join(folder, f"{'test' if which == 'test' else 'snap'}_{i:02d}_{step['code']}_{t:05.2f}.png"))


def join(folder, steps, name):
    missing = [s["code"] for i, s in enumerate(steps) if not os.path.exists(piece(folder, i, s))]
    if missing:
        raise SystemExit("not drawn yet: " + " ".join(missing))
    listed, out = os.path.join(folder, "list.txt"), os.path.join(folder, name + ".mp4")
    with open(listed, "w", encoding="utf-8") as f:
        f.writelines(f"file '{os.path.basename(piece(folder, i, s))}'\n" for i, s in enumerate(steps))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", listed, "-c:v", "libx264", "-preset", "medium",
                    "-crf", "24", "-pix_fmt", "yuv420p", *film.BT709, "-movflags", "+faststart", out], check=True)
    print(f"wrote {out}: {os.path.getsize(out) / 1e6:.1f} MB, {sum(s['dur'] for s in steps):.0f} s")


def pictures(folder, test):
    for name, step in test.pictures().items():
        img = next(film.pictures(step, [step["dur"] - 0.01], functools.partial(pose, step)))[0]
        img.convert("RGB").save(os.path.join(folder, name + ".jpg"), quality=88)


def main():
    which, what = sys.argv[1], sys.argv[2]
    folder = os.path.join(sys.argv[3] if len(sys.argv) > 3 else OUT, which + "_test")
    os.makedirs(folder, exist_ok=True)
    test = importlib.import_module(FILMS[which])
    if what != "join":
        film.window()
        test.build()
        if what == "pictures":
            pictures(folder, test)
        else:
            draw(folder, test.STEPS, what)
    if what in ("all", "join"):
        join(folder, test.STEPS, test.NAME)


if __name__ == "__main__":
    main()
