"""Step-by-step assembly video of the DeteCam receiver.  Design values, not measured.  The steps have the names of
hardware/조립_순서.md; two of them that are shown together are joined with a + (A1+A2), one shown in parts has letters (C8a, C8b).
Printed parts come from hardware/cad/printed_parts.py (CadQuery), bought parts from bought_parts.py with the seller photos on
their flat faces.  VTK draws off screen in the light of studio.py, PIL writes the Korean words, ffmpeg makes one piece of film
for every step and joins them.  1920 x 1080; 15 pictures are drawn for a second of film, and none while nothing moves.

  D="xvfb-run -a -s '-screen 0 1920x1080x24' python3 hardware/assembly_visuals/make_assembly_video.py"
  $D test                    the last picture of every step -> out/test_*.png
  $D snap:C7@7,C9@12         pictures of these steps at these times -> out/snap_*.png
  $D all                     the pieces that are missing (out/C9.mp4 ...), then join.  Stopped?  The same command goes on
  $D C3,C4                   draws these steps again;  then:
  $D join                    out/조립_시뮬레이션.mp4 (720 lines; join1080 keeps 1080) and .gif from the pieces
A second word is another folder than out/ (all /tmp/video).

The files: scene_style (colours), scene_items (one thing of the scene), scene_places (fixed places), scene_wires, scene_build
(everything together), assembly_views (cameras), assembly_steps (captions and what moves when), assembly_play (plays a step),
assembly_overlay (what is written over the picture), assembly_cards (cards of the parts)."""
import bisect
import functools
import math
import os
import subprocess
import sys
import time

import numpy as np
import vtk
from PIL import Image

from assembly_cards import LIGHT, WIN_C, card_side, draw_dims, intro_card, intro_card_at, intro_pose, intro_scene, measure_card
from assembly_overlay import (INTRO, Pen, STEP_PARTS, WIRE_ENDS, below, change_times, font, overlay, progress, project,
                              step_parts, wire_ends, wire_place)
from assembly_play import apply, camera_turn, ease, State
from assembly_steps import STEPS, measure_intro
from assembly_views import corners, fit_view
from parts_common import ZP
from scene_build import build
from scene_items import REN, SCENE
from scene_style import DRAW_FPS, FPS, H, HERE, OUT, SCALE, SKY, W, pla
from studio import light_up, material
import wire_focus


WIRE_WIN = (0.30, -0.05)      # in the steps of WIRE_ENDS the picture stands this much to the left (window centre), the list of
                              # wires on the right


ROOM = (92.0, 570.0)          # the views of assembly_steps fill the picture between the title and the caption, here


def framed(step):
    """(view, window centre) of a step in the film.  Where the amber box of care_notes stands on the caption, the
    picture is made smaller and moves up, so that it ends above the box.  The viewer shows the view as it is."""
    (pos, foc), wc = step["view"], np.array(WIRE_WIN if step["code"] in WIRE_ENDS else (0.0, 0.0))
    if step.get("care") and not any(op[0] == "print_bed" for op in step["ops"]):     # (A1 is fitted over the boxes)
        s = min(1.0, (below(step)[3] - 8.0 - ROOM[0]) / (ROOM[1] - ROOM[0]))
        pos = np.asarray(foc) + (np.asarray(pos) - np.asarray(foc)) / s
        wc = wc * s - (0.0, (H / 2.0 - ROOM[0]) * (1.0 - s) / (H / 2.0))
    return (pos, foc), wc


def win_centre(wc, prev, t):
    """Window centre of a step (wc) at time t: it glides from the centre of the step before (prev, None = a cut), like the camera."""
    f = ease(t / 1.2) if prev is not None else 1.0
    return (1 - f) * np.asarray(prev if prev is not None else wc, float) + f * wc


def set_cam(view, prev_view, t, step, extra_az=0.0):
    f = ease(t / 1.2) if prev_view is not None else 1.0
    pos0, foc0 = prev_view if prev_view is not None else view
    pos1, foc1 = view
    pos = (1 - f) * np.asarray(pos0) + f * np.asarray(pos1)
    foc = (1 - f) * np.asarray(foc0) + f * np.asarray(foc1)
    if extra_az:
        v = pos - foc
        a = math.radians(extra_az)
        v = np.array([v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a), v[2]])
        pos = foc + v
    c = REN.GetActiveCamera()
    c.SetFocalPoint(*foc)
    c.SetPosition(*pos)
    c.SetViewUp(0, 0, 1)
    c.SetViewAngle(30)
    REN.ResetCameraClippingRange()


WINDOW = []
SIZE = [round(W * SCALE), round(H * SCALE)]                  # of the pictures (make_exterior_stills.py sets its own)


def window():
    """The one off-screen window of the scene (made at the first call: VTK looks for the X server then)."""
    if not WINDOW:
        rw = vtk.vtkRenderWindow()
        rw.SetOffScreenRendering(1)
        rw.AddRenderer(REN)
        rw.SetSize(*SIZE)
        rw.SetMultiSamples(0)                    # the shade pass of the studio does its own smoothing
        below, above = SKY
        REN.SetBackground(*below)
        REN.SetBackground2(*above)
        REN.GradientBackgroundOn()
        LIGHT.append(light_up(REN))
        WINDOW.append(rw)
    return WINDOW[0]


def follow_parts():
    """The pieces that an item is made of take its place and are shown or hidden with it."""
    for it in SCENE.values():
        if it.kids:
            it.follow()


def grab(fine=True):
    """The picture of the scene as it stands now.  fine: more samples for the soft shade (a third slower, less grain)."""
    samples = 32 if fine else 16
    if REN.GetSSAOKernelSize() != samples:
        REN.SetSSAOKernelSize(samples)
    follow_parts()
    RW = window()
    RW.Render()
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(RW)
    w2i.ReadFrontBufferOff()
    w2i.Update()
    im = w2i.GetOutput()
    from vtk.util.numpy_support import vtk_to_numpy
    a = vtk_to_numpy(im.GetPointData().GetScalars()).reshape(SIZE[1], SIZE[0], -1)[::-1, :, :3]
    return Image.fromarray(np.ascontiguousarray(a))


PRINT_ACTORS = []
PRINT_BOUNDS = []                                       # corners of the parts on the beds (for the view of A1)


def print_bed(on):
    """A1: the STL files laid out in three rows, each with its number."""
    if not PRINT_ACTORS and on:
        rows = [["B1_plinth_tray", "B2_deck_towers", "H1_box_tray", "H2_box_lid", "H21_head_cover", "H3_sp16t_bridge",
                 "H9_plate_upper", "H16_plate_lower"],
                ["H17_lock_ring_upper", "H18_lock_ring_lower", "H10a_fins_upper_x8", "H10b_fins_lower_x8", "H10c_fin_centre",
                 "B6_bank_sleeve", "H7_column", "H13a_posts_lower_x3", "H13b_posts_upper_x3", "H15_centre_strip",
                 "H11_column_sleeve", "H12_rail_buttress", "W1_wall_bracket"],                      # W1 is high, so at the end: there is nothing behind it
                ["B3_tower_cover", "B4_battery_door", "B8_groove_cover", "H4_hub_right", "H5_trunnion_left", "B5_tower_cap",
                 "H6_trunnion_clip", "H22_cover_soffits_x2", "H8_rails_x2", "H20_tmc_finger", "H23_drum", "T1_gap_gauge",
                 "H24_window_cover", "H25_column_clip"]]
        x, y, rowh, last = 0.0, 0.0, 0.0, 0
        for row, f in ((k, f) for k, row in enumerate(rows) for f in row):
            r = vtk.vtkSTLReader()
            r.SetFileName(os.path.join(HERE, "..", "cad", "stl", f + ".stl"))
            r.Update()
            pd = r.GetOutput()
            b = pd.GetBounds()
            w_, h_ = b[1] - b[0], b[3] - b[2]
            small = w_ < 45 or h_ < 62                  # its label stands in front of it, not on it
            cell = max(w_, 66.0) if small else w_       # ... and needs this much room beside the next one
            if row != last:
                x, y, rowh, last = 0.0, y + rowh + 60, 0.0, row
            m = vtk.vtkPolyDataMapper()
            m.SetInputData(pd)
            a = vtk.vtkActor()
            a.SetMapper(m)
            a.GetProperty().SetColor(*pla(f))
            material(a, "matte")
            x += (cell - w_) / 2
            a.SetPosition(x - b[0], y - b[2], -b[4])
            REN.AddActor(a)
            PRINT_ACTORS.append((a, f.split("_")[0], (x + w_ / 2, y, 0.0) if small else
                                 (x + w_ / 2, y + h_ / 2, min(40.0, b[5] - b[4])), small))
            PRINT_BOUNDS.extend(corners((x, y, 0.0), (x + w_, y + h_, b[5] - b[4])))
            x += (cell + w_) / 2 + 30
            rowh = max(rowh, h_)
    for a, *_ in PRINT_ACTORS:
        a.SetVisibility(1 if on else 0)


def scene_key():
    """What the next picture depends on: the camera, what is shown, where it stands and how it looks."""
    c = REN.GetActiveCamera()
    key = [c.GetPosition(), c.GetFocalPoint(), c.GetWindowCenter()]
    for n, it in SCENE.items():
        if it.actor.GetVisibility():
            m = it.actor.GetUserTransform()
            m = m and m.GetMatrix()
            key.append((n, it.actor.GetProperty().GetOpacity(), it.shown,
                        m and tuple(round(m.GetElement(i, j), 4) for i in range(3) for j in range(4))))
    return key


def pose_card(step, t):
    """A step of cards (P1..P6, M1..M6) at time t: the part turns while its card is new, then stands still to be looked at.
    Gives back what writes the words on the picture."""
    ci, c, _ = intro_card_at(step, t)
    turn = 2.0 if c.get("dims") else 1.0                       # seconds of turning, to the direction given with the card
    intro_scene(c)
    set_cam(intro_pose(c, 0.5 * ease((t - c["t0"]) / turn)), None, 1.0, step)
    REN.GetActiveCamera().SetWindowCenter(*WIN_C)

    def words(img):
        if c.get("dims"):
            draw_dims(img, c, t)
        card = measure_card if c.get("dims") else intro_card
        return card(overlay(img, step, t), c, ci, len(INTRO[step["code"]]["cards"]))
    return words


def pose_step(step, t, st, last_view, last_wc):
    """A step at time t: moves the parts and the camera.  Gives back what writes the words on the picture."""
    apply(st, t, step, None)
    head = None
    if st.nod or st.head_dz or st.head_dx:
        def head(q, nod=math.radians(st.nod), dx=st.head_dx, dz=st.head_dz):
            """Where a point of the head is now."""
            q = np.array(q, float) - [0, 0, ZP]
            q = np.array([q[0] * math.cos(nod) + q[2] * math.sin(nod), q[1], -q[0] * math.sin(nod) + q[2] * math.cos(nod)])
            return q + [dx, 0, ZP + dz]
    view, wc = wire_focus.camera(step, t, *framed(step), below(step)[3], lambda q, n: wire_place(n, st, head)(np.asarray(q, float)))
    set_cam(view, last_view, t, step, extra_az=camera_turn(step, t))
    REN.GetActiveCamera().SetWindowCenter(*win_centre(wc, last_wc if last_view is not None else None, t))

    def words(img):
        if any(op[0] == "print_bed" for op in step["ops"]):
            d, f = Pen(img), font(20, True)
            for _, lab, c, under in PRINT_ACTORS:
                x, y = project(c)
                y += 34 * under
                tw = d.textlength(lab, font=f)
                d.rounded_rectangle((x - tw / 2 - 6, y - 30, x + tw / 2 + 6, y - 4), 6, fill=(255, 255, 255, 230))
                d.text((x - tw / 2, y - 29), lab, font=f, fill=(20, 30, 50, 255))
        return overlay(img, step, t, head, st)
    words.look = lambda img: wire_focus.step_back(img, step, t, window(), [xy for _, xy in wire_ends(step, t, st, head)])
    return words


def pictures(step, times, pose):
    """(picture, True if it was drawn) of a step at every one of the times.  A picture is drawn only when something moved.  When
    all stands still it is drawn once more with the finer soft shade, and that one stays until something moves again; when only
    words change they are written on it again."""
    changes = change_times(step)
    scene, said, fine, bare, full = None, None, False, None, None
    for t in times:
        words = pose(t)
        now, saying = scene_key(), bisect.bisect_right(changes, t + 1e-6)
        moved = now != scene
        drawn = moved or not fine
        if drawn:
            fine = not moved or len(times) == 1
            bare = getattr(words, "look", lambda img: img)(grab(fine))
        if drawn or saying != said:
            full = words(bare.copy())
        scene, said = now, saying
        yield full, drawn


def encoder(path):
    """ffmpeg, taking raw pictures and writing one piece of the film (good quality: join() makes the small file)."""
    return subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{SIZE[0]}x{SIZE[1]}",
                             "-r", str(DRAW_FPS), "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-r", str(FPS), "-c:v", "libx264",
                             "-preset", "veryfast", "-crf", "15", "-pix_fmt", "yuv420p", *BT709, path], stdin=subprocess.PIPE)


BT709 = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]


def piece(code):
    return os.path.join(OUT, f"{code}.mp4")


def prepare():
    """The window, the scene, the cards and the lists: everything before the first picture."""
    os.makedirs(OUT, exist_ok=True)
    window()
    build()
    import assembly_tables
    INTRO.update(assembly_tables.intro_cards(SCENE, assembly_tables.build_info(SCENE, *assembly_tables.docs())[0]))
    for sec in INTRO.values():
        sec["cards"] = [card_side(c) for c in sec["cards"]]
    INTRO.update(measure_intro())
    STEP_PARTS.update(step_parts())


def render(which):
    """which: "all" (every piece that is missing, then join), "test", "snap:CODE@TIME,...", "cards" or codes of steps."""
    prepare()
    snaps = {}
    if which.startswith("snap:"):
        for it_ in which[5:].split(","):
            c_, t_ = it_.split("@")
            snaps.setdefault(c_, []).append(float(t_))
    st, view, wc, n = State(), None, None, len(STEPS)
    done = [st_["code"] for st_ in STEPS if which == "all" and os.path.exists(piece(st_["code"]))]
    left = sum(st_["dur"] for st_ in STEPS if st_["code"] not in done)
    spent = made = 0.0
    for idx, step in enumerate(STEPS):
        code, cards = step["code"], step.get("intro")
        last_view, last_wc = view, wc
        bed = any(op[0] == "print_bed" for op in step["ops"])
        if bed:
            print_bed(True)
            step["view"] = fit_view(PRINT_BOUNDS, -90, 62, (40, 100, 1240, below(step)[3] - 10))
        view, wc = (None, None) if cards else framed(step)                                      # after the cards: a cut
        film = (which == "all" and code not in done) or code in which.split(",")
        nf = int(round(step["dur"] * DRAW_FPS))
        if which == "cards" and cards:
            times = [(c["t0"] + c["t1"]) / 2 + 0.3 for c in INTRO[code]["cards"]]
        elif code in snaps:
            times = sorted(min(step["dur"] - 0.01, t) for t in snaps[code])
        elif which == "test":
            times = [step["dur"] - 0.01]
        else:
            times = [i / DRAW_FPS for i in range(nf)] if film else []
        if times:
            t_start = time.time()
            print_bed(bed)
            if cards:
                saved = {nm: it.actor.GetProperty().GetOpacity() for nm, it in SCENE.items()}
                LIGHT[0].SetIntensity(1.1)                     # the cards: one part at a time, seen from the side
                pose = functools.partial(pose_card, step)
            else:
                pose = functools.partial(pose_step, step, st=st, last_view=last_view, last_wc=last_wc)
            if film:
                proc, drawn = encoder(piece(code) + ".part.mp4"), 0
                for t, (img, new) in zip(times, pictures(step, times, pose)):
                    proc.stdin.write(progress(img.copy(), step, t, idx, n).tobytes())
                    drawn += new
                proc.stdin.close()
                if proc.wait() != 0:
                    raise SystemExit(f"ffmpeg failed on {code}")
                os.replace(piece(code) + ".part.mp4", piece(code))
                spent, made = spent + time.time() - t_start, made + step["dur"]
                print(f"{time.strftime('%H:%M:%S')} {code:6s} {nf:4d} pictures, {drawn:4d} drawn, {time.time() - t_start:6.1f} s"
                      + (f"; {idx + 1} of {n} steps, about {(left - made) * spent / made / 60:.0f} min to go" if which == "all" else ""), flush=True)
            else:
                for t in times:
                    img = next(pictures(step, [t], pose))[0]
                    progress(img, step, t, idx, n).save(os.path.join(OUT, f"{'test' if which == 'test' else 'snap'}_{idx:02d}_{code}_{t:05.2f}.png"))
            if cards:
                REN.GetActiveCamera().SetWindowCenter(0.0, 0.0)
                LIGHT[0].SetIntensity(0.6)
                for nm, op_ in saved.items():
                    SCENE[nm].actor.GetProperty().SetOpacity(op_)
            print_bed(False)
        apply(st, step["dur"] + 1.0, step, None)               # what the step leaves behind, drawn or not
        st.nod = 0.0
    if which == "all":
        join()


GIF = (("C7", 0.3, 3.8), ("C9", 14.0, 18.0), ("D9", 1.2, 4.8), ("D12a", 2.8, 5.8), ("F4b", 1.1, 5.0), ("G5", 4.0, 7.4), ("완성", 0.6, 5.6))


def join(lines=720):
    """Joins the pieces to out/조립_시뮬레이션.mp4 (under 95 MB: GitHub takes no file over 100 MB) and cuts the short gif out of them.

    720 lines are what the layout of the film is made for, and every step has a page with its own moving picture (make_step_pages.py)."""
    missing = [st_["code"] for st_ in STEPS if not os.path.exists(piece(st_["code"]))]
    if missing:
        raise SystemExit("not drawn yet: " + " ".join(missing))
    lst, film = os.path.join(OUT, "list.txt"), os.path.join(OUT, "조립_시뮬레이션.mp4")
    with open(lst, "w", encoding="utf-8") as f:
        f.writelines(f"file '{os.path.basename(piece(st_['code']))}'\n" for st_ in STEPS)
    for crf in (23, 25, 27):
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-vf", f"scale=-2:{lines}:flags=lanczos",
                        "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p", *BT709, "-movflags", "+faststart",
                        film], check=True)
        mb = os.path.getsize(film) / 1e6
        print(f"wrote {film}: {mb:.1f} MB (crf {crf})", flush=True)
        if mb < 95.0:
            break
    cut = "".join(f"[{i}:v]trim={a}:{b},setpts=PTS-STARTPTS[v{i}];" for i, (_, a, b) in enumerate(GIF))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + [x for c, _, _ in GIF for x in ("-i", piece(c))] + ["-filter_complex",
                    cut + "".join(f"[v{i}]" for i in range(len(GIF))) + f"concat=n={len(GIF)}:v=1,fps=7,scale=560:-1:flags=lanczos,split[a][b];"
                    "[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
                    "-loop", "0", film[:-4] + ".gif"], check=True)
    print(f"wrote {film[:-4]}.gif: {os.path.getsize(film[:-4] + '.gif') / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        OUT = os.path.abspath(sys.argv[2])
    if sys.argv[1:2] in (["join"], ["join1080"]):
        join(1080 if sys.argv[1] == "join1080" else 720)
    else:
        render(sys.argv[1] if len(sys.argv) > 1 else "test")
