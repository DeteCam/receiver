"""All printed-part code under one name: `import printed_parts as P` gives every size, solid tool, part builder and the parts
table of the modules below, for example P.BX, P.B(...), P.box_tray(), P.all_world().

    dimensions.py     sizes and positions
    solids.py         boxes, cylinders, prisms, nut pockets, raised text
    rf_cabling.py     bodies of the RF connectors, cable runs in the head box
    head_box.py       electronics box, lid, SP16T shelf, clamp of the motor driver
    tilt_drive.py     hub, cord drum, spring, left axle, gap gauge
    antenna_ring.py   column, rails, ring plates, fins, twist rings, posts, centre strip
    head_cover.py     head cover and its two soffit strips
    base_stand.py     tray, deck with both towers, their covers, battery door, marker holders
    wall_bracket.py   wall bracket
    export_stl.py     parts table, assembled receiver, STL files

Run:  python3 hardware/cad/printed_parts.py   (same as export_stl.py: writes hardware/cad/stl/*.stl)"""
import sys
import types

from dimensions import *        # noqa: F401,F403
from solids import *            # noqa: F401,F403
from rf_cabling import *        # noqa: F401,F403
from head_box import *          # noqa: F401,F403
from tilt_drive import *        # noqa: F401,F403
from antenna_ring import *      # noqa: F401,F403
from antenna_ring import _bosses, _common_holes, _fin_local, _fin_slot, _slot_ribs      # noqa: F401
from head_cover import *        # noqa: F401,F403
from head_cover import _cov_limit, _cov_skin                                            # noqa: F401
from base_stand import *        # noqa: F401,F403
from base_stand import _bell_pts, _flare, _left_fairing_pts, _rr_prism, _tray_cavity    # noqa: F401
from wall_bracket import *      # noqa: F401,F403
from wall_bracket import _peg_outline                                                   # noqa: F401
from export_stl import *        # noqa: F401,F403
from export_stl import _sheet, main                                                     # noqa: F401

SOURCES = ("dimensions", "solids", "rf_cabling", "head_box", "tilt_drive", "antenna_ring", "head_cover", "base_stand",
           "wall_bracket", "export_stl")


class _OneName(types.ModuleType):
    """`P.NAME = value` in a script reaches every module that uses NAME, so the parts built after it have the new value.
    Sizes that dimensions.py calculates from NAME keep their value: change NAME in that file to move them too."""

    def __setattr__(self, name, value):
        for module in (sys.modules[s] for s in SOURCES):
            if hasattr(module, name):
                setattr(module, name, value)
        super().__setattr__(name, value)


sys.modules[__name__].__class__ = _OneName

if __name__ == "__main__":
    main()
