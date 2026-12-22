"""Text format helpers of the KiCad schematic files: grid units, quoting and fixed identifiers."""
import uuid

GU = 2.54                                          # one grid unit in mm. All drawing coordinates are in grid units
NAMESPACE = uuid.UUID("6f0e7c1e-3b8e-4d0a-9a58-0d7e2c2c0001")
FACE = '(font (face "Noto Sans CJK KR") (size'      # the KiCad stroke font has no Hangul
_count = [0]


def uid(tag=""):
    """Identifier made from the tag and a running number, so that a rebuild gives the same file."""
    _count[0] += 1
    return str(uuid.uuid5(NAMESPACE, "%s-%d" % (tag, _count[0])))


def n(v):
    """Grid units -> text in mm."""
    return ("%.4f" % (v * GU)).rstrip("0").rstrip(".")


def m(v):
    """Number that is already in mm -> text."""
    return ("%.4f" % v).rstrip("0").rstrip(".")


def q(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'
