"""Lets the program import the modules of the neighbouring folders, such as head_link and csi_record."""
import sys
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parents[2]

for _folder in ("firmware/host", "csi_capture/tools"):
    if str(REPOSITORY / _folder) not in sys.path:
        sys.path.append(str(REPOSITORY / _folder))
