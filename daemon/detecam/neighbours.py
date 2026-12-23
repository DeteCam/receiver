"""Lets the program import the modules of the neighbouring folders, such as head_link and csi_record.

camera_judge comes from another repository, https://github.com/DeteCam/ai, which must lie beside this one. Only the real
receiver needs it.
"""
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]

for _folder in ("firmware/host", "csi_capture/tools", "../ai/model"):
    if str(REPOSITORY / _folder) not in sys.path:
        sys.path.append(str(REPOSITORY / _folder))
