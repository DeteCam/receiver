"""The order of a measurement: three poses of the head and, in each, the 17 states of the antenna switch.

A pose ends as it begins, with all antennas off. Then only the anchor is left, which shows the sign of the card without
doubt, and from both ends the sign can be followed through the antennas in between (spec FR-4).

Knows the head only by the calls of HeadLink (firmware/host/head_link.py) and the packets only by their number.
"""
import statistics
import time
from dataclasses import dataclass

from .recording import POSES_DEG, STATES

# Packets this close to a change of the switch get no number later. The limit is 10 ms (GUARD_S of antenna_tagger.py).
# The rest is for the clock of the card, which is known a little better at the end than while the packets come.
SETTLE_S = 0.012
ENOUGH, ENOUGH_ALL_OFF = 5, 3   # packets in a state
LONGEST_S = 1.0                 # in a state: twice as long as a camera with 10 packets per second needs
MOST_OFF_DEG = 0.2              # from the middle of the pose
POLL_S = 0.002
ROUND = (*range(STATES), 0)     # the states of a pose, in this order


def enough(state):
    return ENOUGH if state else ENOUGH_ALL_OFF


def expected_s(packets_per_s):
    """How long all states take together, without the movements of the head."""
    def stay(packets):
        if packets > packets_per_s * LONGEST_S:
            return 2 * (LONGEST_S + 2 * SETTLE_S)       # comes again at the end of the pose
        return packets / packets_per_s + 2 * SETTLE_S
    return len(POSES_DEG) * sum(stay(enough(state)) for state in ROUND)


@dataclass
class Visit:
    """A stretch of time in one state of the switch."""
    start_s: float              # when the switch changed, on the clock of the packets
    pose: int
    state: int
    enough: bool = False        # packets have come in time
    angle: object = None        # of the head in this time (head_link.Angle), None if the sensor gave nothing
    counts: bool = True         # False: the head was off its place, or the stretch only ends a round


class TimeUp(Exception):
    pass


class Sweep:
    def __init__(self, head, heard, deadline_s, clock=time.time, sleep=time.sleep):
        """heard(since_s): packets that have arrived since then; with two transmitters, of the one that sent fewer."""
        self._head, self._heard, self._deadline = head, heard, deadline_s
        self._clock, self._sleep = clock, sleep
        self.visits = []                # in the order of time

    def run(self):
        """Returns False if the time was up before the end. What has been measured until then is in `visits`."""
        try:
            for pose in range(len(POSES_DEG)):
                if not self._measure(pose):
                    # The head did not stand still: once more from the beginning, and this time take it as it is.
                    for visit in self.visits:
                        visit.counts &= visit.pose != pose
                    self._measure(pose)
            return True
        except TimeUp:
            self._end_round()
            return False

    def _measure(self, pose):
        """Returns False if a state was off the pose's angle twice."""
        self._check_time()
        self._head.nod(POSES_DEG[pose])
        visits = [self._visit(pose, state) for state in ROUND]
        self._end_round()
        middle = _middle(visits)
        again = [visit for visit in visits if not visit.enough or _is_off(visit, middle)]
        for visit in again:
            visit.counts = not _is_off(visit, middle)       # packets of a state that was only short stay
        repeated = [self._visit(pose, visit.state) for visit in again]
        if repeated:
            self._end_round()
        return not any(_is_off(visit, middle) for visit in repeated)

    def _visit(self, pose, state):
        """Stays in a state until enough packets have come, or LONGEST_S."""
        visit = self._switch(pose, state)
        since = visit.start_s + SETTLE_S
        while not visit.enough and self._clock() < visit.start_s + LONGEST_S:
            self._check_time()
            self._sleep(POLL_S)
            visit.enough = self._heard(since) >= enough(state)
        self._sleep(SETTLE_S)           # or the last packet would be too close to the next change
        return visit

    def _end_round(self):
        """All antennas off. The head tells the angle of a state when the state ends."""
        if self.visits:
            self._switch(self.visits[-1].pose, 0).counts = False

    def _switch(self, pose, state):
        change = self._head.switch(state)
        if self.visits:
            self.visits[-1].angle = change.angle
        self.visits.append(Visit(change.time, pose, state))
        return self.visits[-1]

    def _check_time(self):
        if self._clock() >= self._deadline:
            raise TimeUp


def _middle(visits):
    known = [visit.angle.mean for visit in visits if visit.angle is not None]
    return statistics.median(known) if known else 0.0


def _is_off(visit, middle):
    return visit.angle is not None and abs(visit.angle.mean - middle) > MOST_OFF_DEG
