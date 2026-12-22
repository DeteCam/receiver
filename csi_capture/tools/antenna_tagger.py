"""Works out which antenna was on when each packet arrived.

The switch times are on the clock of this computer (SwitchChange.time of firmware/host/head_link.py). The packets carry two
times: the card's own clock, which is exact but counts from its own zero, and the time at which VesperCSI got the record,
which is on our clock but late by the wait in the queues. A packet cannot be got before it arrives, so the shortest wait
nearby gives the offset between the clocks. Packets close to a switch change get no antenna.
"""
import numpy as np

UNKNOWN = -1
GUARD_S = 0.010             # spec FR-3: drop 10 to 20 ms before and after a change. The plan starts with 10; set it on the bench
CLOCK_WINDOW_S = 5.0        # short enough for the drift between two crystals (under 0.3 ms), long enough for a short wait
LONGEST_WAIT_S = 0.2        # a longer wait means that one of the clocks was set anew nearby
_WRAP = 2 ** 32


def card_seconds(card_times_us):
    """The card's 32-bit microsecond clock without its jumps back to 0. For packets less than 35 minutes apart."""
    times = np.asarray(card_times_us, np.int64)
    steps = (np.diff(times) + _WRAP // 2) % _WRAP - _WRAP // 2
    return (times[:1].sum() + np.concatenate([[0], np.cumsum(steps)])[:len(times)]) / 1e6


def arrival_times(card_times_us, host_times_s):
    """Arrival time of each packet on this computer's clock; NaN where the two clocks do not fit together."""
    card = card_seconds(card_times_us)
    host = np.asarray(host_times_s, float)
    arrival = np.full(len(card), np.nan)
    if len(card) == 0:
        return arrival
    offset = host - card
    shortest = _windowed_minimum(host, offset)
    fits = (offset - shortest <= LONGEST_WAIT_S) & (host > 0)
    arrival[fits] = (card + shortest)[fits]
    return arrival


def tag(arrival_s, change_times_s, states, guard_s=GUARD_S):
    """State of the switch (0 = all off, 1..16) for each packet, or UNKNOWN.

    change_times_s, states: one entry for each change of the switch, in the order of time.
    """
    arrival = np.asarray(arrival_s, float)
    changes = np.asarray(change_times_s, float)
    if np.any(np.diff(changes) < 0):
        raise ValueError("the switch changes are not in the order of time")
    edges = np.concatenate([[np.inf], changes, [np.inf]])           # no state before the first change
    states = np.concatenate([[UNKNOWN], np.asarray(states, int)])
    last = np.searchsorted(changes, arrival, side="right")          # NaN sorts behind every change
    settled = (arrival - edges[last] >= guard_s) & (edges[last + 1] - arrival >= guard_s)
    return np.where(settled, states[last], UNKNOWN)


def _windowed_minimum(times, values):
    """Smallest value within CLOCK_WINDOW_S around each time."""
    order = np.argsort(times, kind="stable")
    sorted_times, sorted_values = times[order], values[order]
    first = np.searchsorted(sorted_times, times - CLOCK_WINDOW_S / 2, side="left")
    end = np.searchsorted(sorted_times, times + CLOCK_WINDOW_S / 2, side="right")
    return np.array([sorted_values[a:b].min() for a, b in zip(first, end)])
