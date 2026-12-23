"""Signals of a camera in a small room, made by the simulation's own code, and the recording that carries them."""
import time

import numpy as np

import phone  # noqa: F401  (finds the package detecam)
from detecam import locate
from detecam.recording import POSES_DEG, Recording

import estimator_engine as engine  # noqa: E402  (detecam.locate has made the simulation's folder known)

SIZE = (2.3, 3.6, 2.3)
CAMERA = (1.62, 2.31, 1.13)
SPOTS = (((0.45, 0.55, 1.45), 40.0), ((0.40, 3.10, 1.30), -35.0), ((1.95, 1.60, 0.80), 110.0))     # place, yaw
LOOKS = [(locate.HEAD if pose == 0 else f"{locate.HEAD}_t{pose:+d}", 0.0,
          (0.117 * np.sin(np.radians(pose)), 0.0, 0.117 * (np.cos(np.radians(pose)) - 1.0))) for pose in POSES_DEG]
OPTIONS = {"pol": 2, "look_disp": True}
ANCHOR = 0.67 * 0.5 * np.exp(0.4j)      # B / A with all antennas off, as designed (ANCHOR_H4, 6 dB attenuator)


def antenna_tables():
    """In the simulation's form: {(name of the head and pose, band): table}."""
    return np.load(locate.TABLE_FILE, allow_pickle=True).item()


def scene(camera=CAMERA, spots=SPOTS):
    """The camera's direct path and one reflection from each wall, floor, and ceiling."""
    sc = engine.Scene.__new__(engine.Scene)
    sc.D, sc.scene_id, sc.band, sc.fc, sc.seed = {}, "daemon_test", "2g4", 2437e6, 0
    sc.dims, sc.cams = np.array(SIZE), np.array([camera])
    sc.nodes, sc.yaw = np.array([place for place, _ in spots]), np.radians([yaw for _, yaw in spots])
    sc.n_spot, sc.n_cam, sc.spot_ids, sc.n_rng, sc.pair_mask = len(spots), 1, np.arange(len(spots)), None, None
    images = [np.array(camera)]
    for axis in range(3):
        for wall in (0.0, SIZE[axis]):
            image = np.array(camera)
            image[axis] = 2 * wall - image[axis]
            images.append(image)
    way = np.array(images)[None, :] - sc.nodes[:, None]                                             # [spot, path, xyz]
    length = np.linalg.norm(way, axis=2)
    strength = np.array([1.0] + [0.35] * 6) / length * np.exp(-2j * np.pi * sc.fc * length / engine.C0)
    sc.paths = {"a": np.stack([0.9 * strength, 0.45j * strength], axis=1)[None].astype(np.complex64),
                "tau": length[None] / engine.C0,
                "th": np.arccos(way[..., 2] / length)[None], "ph": np.arctan2(way[..., 1], way[..., 0])[None]}
    return sc


def conditions():
    """The simulation's design conditions with its noise, but without wrong constants, places, and angles."""
    exact = dict.fromkeys(("cal_phase_deg", "cal_amp_db", "sig_xy", "sig_z", "sig_head", "sig_tilt", "sig_nod"), 0.0)
    return {**engine.cond_params("design", "2g4"), **exact, "sig_dims": (0.0, 0.0, 0.0), "near": True}


def recording(x, df, calibration, packets=5, targets=1, seed=0):
    """A recording whose responses are x: [pose, 17, column] of each transmitter. With flipped signs, rows in any order,
    packets of any strength, and the antennas' ports in the order of the switch. Conjugated, as the card writes it."""
    dice = np.random.default_rng(seed)
    x = np.asarray(x).reshape(targets, len(POSES_DEG), 17, len(df))
    anchor = (calibration.anchor or ANCHOR) * np.exp(-2j * np.pi * 1.5e-9 * df)        # 1.5 ns longer than the way of A
    csi, label = [], []
    for source in range(targets):
        for pose in range(len(POSES_DEG)):
            for state in np.repeat(np.arange(-1, 17), packets):
                a = x[source, pose, 16] * dice.uniform(0.5, 2.0) * np.exp(2j * np.pi * dice.random())
                ring = 0.0
                if state > 0:
                    element = calibration.element_of_port[state - 1]
                    ring = calibration.port[element] * x[source, pose, element] / x[source, pose, 16]
                b = dice.choice((-1, 1)) * (ring + anchor) * a
                csi.append((a, b) if dice.random() < 0.5 else (b, a))
                label.append((source, pose, state))
    source, pose, state = np.array(label).T
    n = len(csi)
    csi = np.conj(np.array(csi, np.complex64))[:, :, None, :]
    return Recording(csi=csi, freq_hz=2437e6 + df, rssi=np.zeros((n, 2)),
                     t_host=time.time() + np.arange(n), t_card=np.arange(n), source=source, pose=pose, state=state,
                     angle=np.full((3, 17, 3), np.nan), switch_log=np.zeros((0, 3)), short=np.zeros((0, 2)), meta={})
