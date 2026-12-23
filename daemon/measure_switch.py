"""Bench test of the antenna switch, before it goes into the receiver: which port does each state open, how much of the
signal gets lost, how much leaks in through a closed port, and how fast does it change?

    sudo python3 measure_switch.py 02:00:00:00:00:01 --channel 6

A power divider sends one half of an antenna's signal straight to port 1 of the AX210, and the other half through the
switch to port 2. The gap between the two levels is then the switch alone, even while people walk around. The program
says which cable to move next. Like firmware/host/bench_test.py it talks Korean, because a person follows it.

Each port adds one line to a table. How to do the whole test: hardware/SP16T_도착_시험.md
"""
import argparse
import csv
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import numpy as np

from detecam.capture import WIDTHS, Capture, CaptureError, Channel
from detecam.monitor import REGION
from record_two_ports import START_S, STEP_S, free_card, missing
from run_receiver import DATA

from antenna_tagger import GUARD_S, arrival_times, tag          # detecam/neighbours.py has found the folders of these
from head_link import STATES, HeadError, HeadLink
from terminals import levels_dbm, row_sizes_db

TABLE = "bench/switch.csv"
PORTS = range(1, STATES)        # printed on the board: RF1 to RF16
CABLE_DB = 0.2                  # the cable from the switch to port 2, which the way without the switch does not have
PACKETS, FEWEST = 5, 3          # in a state, and in each of two rounds
LONGEST_S = 1.0                 # wait for them
STILL = 60                      # packets while the switch does not matter
SETTLE_S = GUARD_S + 0.002      # packets closer to a change get no state (detecam/sweep.py)
POLL_S, LATE_S = 0.002, 0.1
TOGGLES, TOGGLE_S = 400, 0.05   # to see how fast the switch changes
STRAY = 0.002                   # share of packets with a wrong level that may be chance
STRAY_DB = 3.0                  # packets further from the median do not count

# What decides whether the switch goes back to the seller: hardware/처음_켜기와_점검.md, section 2.
ISOLATION_DB = 30.0
SELLER_DB = {"2.4": 3.4, "5": 4.9}      # loss that the seller measured, at 3 and at 5 GHz
MORE_LOSS_DB, MOST_LOSS_DB = 2.0, 4.0   # beyond the seller's value: fine, and still usable
CLOSED_DB = 15.0                # a port with more loss than this is not open
HIDDEN_DB = 3.0                 # a leak this close to what an empty port shows could be anything below it
STRONGEST_DBM, WEAKEST_DBM = -25.0, -50.0       # without the switch: in between the card is neither blind nor deaf


class TooFewPackets(Exception):
    pass


@dataclass(frozen=True)
class Port:
    number: int                 # RF1 to RF16
    losses_db: tuple            # from this port to the common one, in each of the 17 states

    @property
    def state(self):
        """The one that opens this port."""
        return int(np.argmin(self.losses_db))

    @property
    def loss_db(self):
        return self.losses_db[self.state]

    @property
    def leak(self):
        """The state that lets the most through although it should open another port."""
        return min((state for state in range(STATES) if state != self.state), key=lambda state: self.losses_db[state])

    @property
    def isolation_db(self):
        return self.losses_db[self.leak] - self.loss_db

    @property
    def is_open(self):
        return self.loss_db < CLOSED_DB and self.state != 0


class Bench:
    """The card and the switch while the cables are moved by hand."""

    def __init__(self, head, capture, address, clock=time.time, sleep=time.sleep):
        self._head, self._capture, self._address = head, capture, address
        self._clock, self._sleep = clock, sleep
        self._side = self._straight = None
        self.floor_db = None            # loss that the card shows when nothing is plugged into port 2

    def start(self, channel):
        self._capture.start([self._address], channel)
        asked = self._clock()
        while not self._capture.running:
            if self._clock() - asked > START_S:
                raise CaptureError("VesperCSI does not begin to listen")
            self._sleep(STEP_S)

    # ------------------------------------------------------------ what each step gives

    def without_switch(self):
        """The usual level of each port of the card while both get the signal."""
        self._straight = self._levels([0], STILL)[0]
        return np.median(self._straight, axis=0)

    def without_cable(self):
        """Finds out which port the switch will be on: the one that has just lost its signal. Returns how much."""
        levels = self._levels([0], STILL)[0]
        lost = np.median(self._straight, axis=0) - np.median(levels, axis=0)
        self._side = int(np.argmax(lost))
        self._straight_gap = self._gap(self._straight)
        self.floor_db = self._straight_gap - self._gap(levels)
        return float(lost[self._side])

    def port(self, number):
        levels = self._levels([*range(STATES)] * 2, PACKETS)
        return Port(number, tuple(self._straight_gap - self._gap(levels[state]) - CABLE_DB for state in range(STATES)))

    def settled_after(self, state):
        """How long after a change the packets still show the state before, in seconds."""
        first, changes = self._begin(), []
        for toggle in range(TOGGLES):
            changes.append(self._head.switch(0 if toggle % 2 else state))
            self._sleep(TOGGLE_S)
            self._capture.poll()
        arrival, levels = self._end(first)
        times = np.array([change.time for change in changes])
        last = np.searchsorted(times, arrival, side="right") - 1        # NaN sorts behind every change
        known = (last >= 0) & np.isfinite(arrival) & (arrival < times[-1] + TOGGLE_S)
        if np.count_nonzero(known) < STILL:
            raise TooFewPackets
        since, gaps, is_on = arrival[known] - times[last[known]], self._gaps(levels[known]), last[known] % 2 == 0
        calm = since > TOGGLE_S / 2
        middle = (np.median(gaps[calm & is_on]) + np.median(gaps[calm & ~is_on])) / 2
        late = np.sort(since[(gaps > middle) != is_on])
        chance = int(STRAY * len(since))
        return float(late[-1 - chance]) if len(late) > chance else 0.0

    # ------------------------------------------------------------ inside

    def _levels(self, states, packets):
        """Levels of both ports in dBm: state -> one row for each packet."""
        first, changes = self._begin(), []
        for state in states:
            changes.append(self._head.switch(state))
            self._wait_for(packets, changes[-1].time + SETTLE_S)
        changes.append(self._head.switch(0))
        arrival, levels = self._end(first)
        tags = tag(arrival, [change.time for change in changes], [change.state for change in changes])
        found = {state: levels[tags == state] for state in states}
        if min(map(len, found.values())) < FEWEST:
            raise TooFewPackets
        return found

    def _begin(self):
        self._capture.poll()            # what came while the cables were moved
        return len(self._capture.records)

    def _end(self, first):
        """(arrival, levels) of the sender's packets since then."""
        self._sleep(LATE_S)
        self._capture.poll()
        records = [record for record in self._capture.records[first:] if record.source == self._address]
        return (arrival_times([record.card_time_us for record in records], [record.host_time_s for record in records]),
                levels_of(records))

    def _wait_for(self, packets, since_s):
        until = self._clock() + LONGEST_S
        while self._clock() < until and self._capture.count(self._address, since_s) < packets:
            self._sleep(POLL_S)
            self._capture.poll()
        self._sleep(SETTLE_S)           # or the last packet would be too close to the next change

    def _gaps(self, levels):
        return levels[:, self._side] - levels[:, 1 - self._side]

    def _gap(self, levels):
        """Mean over the packets, without the odd ones."""
        gaps = self._gaps(levels)
        return float(np.mean(gaps[np.abs(gaps - np.median(gaps)) <= STRAY_DB]))


def levels_of(records):
    """In dBm: [packet, port of the card]. The gains tell the gap to some tenths of a dB, the RSSI only to 1 dB."""
    levels = np.array([record.rssi_dbm for record in records], float).reshape(-1, 2)
    both = np.flatnonzero([record.csi.shape[0] == 2 for record in records])
    if len(both):
        fine, known, _ = levels_dbm([row_sizes_db(records[i].csi) for i in both], [records[i].gain for i in both])
        levels[both[known]] = fine[known]
    return levels


# ---------------------------------------------------------------- the steps that a person follows

def name(state):
    return f"CH{state}" if state else "모두 끔"


def measured(ask, measure):
    """The result of measure(). Asks for help until enough packets come."""
    while True:
        try:
            return measure()
        except TooFewPackets:
            ask("   패킷이 모자랍니다. 노트북에서 ping이 돌고 있는지 보고 Enter를 누르세요. ")


def compare_cables(bench, ask, usual_loss_db):
    """The first two steps: without the switch, and with nothing in its place."""
    while True:
        ask("\n1. 스위치 없이: 케이블 2를 피그테일 B에 바로 잇고 Enter ")
        levels = measured(ask, bench.without_switch)
        print(f"   단자 1 {levels[0]:.0f} dBm, 단자 2 {levels[1]:.0f} dBm")
        if max(levels) > STRONGEST_DBM:
            print("   신호가 너무 셉니다. 안테나를 공유기에서 1 m 더 떼고 다시 잽니다.")
            continue
        if max(levels) < WEAKEST_DBM:
            print("   신호가 약합니다. 안테나를 공유기 쪽으로 옮기고 다시 잽니다.")
            continue
        ask("2. 빈 피그테일: 피그테일 B에서 케이블 2를 빼고 Enter ")
        lost = measured(ask, bench.without_cable)
        if lost < CLOSED_DB:
            print(f"   {lost:.0f} dB밖에 줄지 않았습니다. 피그테일 B가 비었는지 보고 처음부터 다시 잽니다.")
            continue
        visible = bench.floor_db - usual_loss_db
        print(f"   {lost:.0f} dB 줄었습니다. 이 연결로는 격리를 {visible:.0f} dB쯤까지 볼 수 있습니다.")
        if visible > ISOLATION_DB + HIDDEN_DB:
            return
        if ask(f"   {ISOLATION_DB:.0f} dB를 확인하기에는 모자랍니다. 안테나를 공유기에 더 가까이 두고 r을, "
               "그대로 가려면 Enter를 누르세요. ").strip().lower() != "r":
            return


def doubt(port, others, limit_db):
    """What a loose plug or a mix-up looks like, or None."""
    if not port.is_open:
        return "플러그를 끝까지 조였는지 보세요."
    same = [other.number for other in others if other.state == port.state]
    if same:
        return f"RF{same[0]}도 {name(port.state)}에서 열렸습니다. 케이블 2가 RF{port.number}에 꽂혔는지 보세요."
    if port.loss_db > limit_db:
        return "손실이 큽니다. 플러그를 끝까지 조였는지 보세요."
    return None


def measure_ports(bench, ask, numbers, limit_db):
    ports, moved = {}, "케이블 3으로 스위치의 RFC와 피그테일 B를 잇고, 케이블 2를"
    for step, number in enumerate(numbers, 3):
        ask(f"{step}. {moved} RF{number}에 꽂고 Enter ")
        moved = "케이블 2를"
        while True:
            ports[number] = port = measured(ask, lambda: bench.port(number))
            print(f"   {name(port.state)}에서 열림, 손실 {port.loss_db:.1f} dB, 격리 {port.isolation_db:.0f} dB"
                  if port.is_open else
                  f"   열리지 않음. 가장 센 상태({name(port.state)})에서도 {port.loss_db:.0f} dB 약함")
            others = [other for other in ports.values() if other is not port]
            if (hint := doubt(port, others, limit_db)) is None:
                break
            if ask(f"   {hint} 고쳤으면 r을, 그대로 두려면 Enter를 누르세요. ").strip().lower() != "r":
                break
    return list(ports.values())


# ---------------------------------------------------------------- the verdict

def judge(ports, band, floor_db, settled_s):
    """(word, lines). Each line: what was looked at, the result, and its own word."""
    good, usable, bad, unknown = "합격", "쓸 수 있음", "반품", "확인 못 함"
    states = [port.state for port in ports]
    shut = [f"RF{port.number}" for port in ports if not port.is_open]
    twice = sorted({name(state) for state in states if states.count(state) > 1})
    if shut:
        lines = [("17상태", f"여는 상태가 없는 포트: {', '.join(shut)}", bad)]
    elif twice:
        lines = [("17상태", f"포트가 둘 열리는 상태: {', '.join(twice)}", bad)]
    else:
        lines = [("17상태", "상태마다 한 포트만 열림", good)]
    opened = [port for port in ports if port.is_open]
    if opened:
        worst = min(opened, key=lambda port: port.isolation_db)
        hidden = worst.losses_db[worst.leak] > floor_db - HIDDEN_DB
        word = good if worst.isolation_db >= ISOLATION_DB else unknown if hidden else bad
        lines.append(("격리", f"가장 작은 포트 RF{worst.number}: {worst.isolation_db:.0f} dB "
                              f"({ISOLATION_DB:.0f} dB 이상이면 합격)", word))
        worst = max(opened, key=lambda port: port.loss_db)
        more = worst.loss_db - SELLER_DB[band]
        word = good if more <= MORE_LOSS_DB else usable if more <= MOST_LOSS_DB else bad
        lines.append(("손실", f"가장 큰 포트 RF{worst.number}: {worst.loss_db:.1f} dB "
                              f"({SELLER_DB[band] + MORE_LOSS_DB:.1f} dB까지 합격)", word))
    if settled_s is not None:
        lines.append(("전환", f"{settled_s * 1000:.1f} ms 안에 바뀜 ({GUARD_S * 1000:.0f} ms보다 짧으면 합격)",
                      good if settled_s < GUARD_S else usable))
    words = [line[2] for line in lines]
    return next(word for word in (bad, unknown, usable, good) if word in words), lines


MEANING = {
    "합격": "이 스위치를 수신기에 넣어도 됩니다.",
    "쓸 수 있음": "넣어도 되지만, 합격하지 못한 줄은 문서의 값을 잰 값으로 고쳐야 합니다.",
    "반품": "먼저 제어선과 플러그를 다시 보고 한 번 더 재세요. 그래도 같으면 반품합니다.",
    "확인 못 함": "격리를 이 연결로는 볼 수 없습니다. 안테나를 공유기에 더 가까이 두고 다시 재세요.",
}


def wide(text, columns):
    """Fills up with spaces. A Korean letter takes two columns of the screen."""
    return text + " " * (columns - sum(1 + (letter >= "\u1100") for letter in text))


def show(ports, word, lines):
    print("\n포트   여는 상태   손실      격리    가장 많이 새는 상태")
    for port in ports:
        values = (f"{port.loss_db:4.1f} dB   {port.isolation_db:3.0f} dB   {name(port.leak)}" if port.is_open else
                  f"{port.loss_db:4.0f} dB")
        print(f"RF{port.number:<5}{wide(name(port.state) if port.is_open else '없음', 12)}{values}")
    print()
    for about, text, result in lines:
        print(f"{wide(result, 12)}{wide(about, 8)}{text}")
    if any(port.is_open and port.state != port.number for port in ports):
        print("포트 번호와 상태 번호가 다릅니다. 배선표 4.2절의 포트 칸을 위의 짝으로 고치세요.")
    print(f"\n{word}: {MEANING[word]}")


def add_to_table(file, channel, ports, word, settled_s):
    """One line for each port, with the loss in all 17 states."""
    states = ["off", *(f"ch{state}" for state in PORTS)]
    columns = ["time", "channel", "port", "opened_by", "loss_db", "isolation_db", "leaks_in", "settled_ms", "result",
               *states]
    file.parent.mkdir(parents=True, exist_ok=True)
    new = not file.exists()
    with open(file, "a", newline="", encoding="utf-8") as table:
        writer = csv.DictWriter(table, columns)
        if new:
            writer.writeheader()
        for port in ports:
            writer.writerow({
                "time": datetime.now().isoformat(timespec="seconds"), "channel": channel.number, "port": port.number,
                "opened_by": port.state if port.is_open else "", "loss_db": round(port.loss_db, 2),
                "isolation_db": round(port.isolation_db, 1), "leaks_in": port.leak,
                "settled_ms": "" if settled_s is None else round(settled_s * 1000, 1), "result": word,
                **{state: round(loss, 1) for state, loss in zip(states, port.losses_db)}})


def run_test(head, capture, address, channel, numbers=PORTS, table=None, ask=input, **times):
    """Leads through all steps. Returns (word of the verdict, ports)."""
    bench = Bench(head, capture, address, **times)
    try:
        bench.start(channel)
        compare_cables(bench, ask, SELLER_DB[channel.band])
        ports = measure_ports(bench, ask, numbers, SELLER_DB[channel.band] + MORE_LOSS_DB)
        settled_s = None
        if ports[-1].is_open:
            print(f"전환 시간을 잽니다. {TOGGLES * TOGGLE_S:.0f}초쯤 걸립니다. 케이블은 그대로 두세요.", flush=True)
            settled_s = measured(ask, lambda: bench.settled_after(ports[-1].state))
    finally:
        capture.stop()
    word, lines = judge(ports, channel.band, bench.floor_db, settled_s)
    show(ports, word, lines)
    if table is not None:
        add_to_table(table, channel, ports, word, settled_s)
        print(f"표에 적었습니다: {table}")
    return word, ports


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("address", help="MAC address of the sender")
    parser.add_argument("--channel", type=int, required=True, help="main channel of the sender: 1 to 13, or 36 to 165")
    parser.add_argument("--width", choices=WIDTHS, default="20", help="width of the channel in MHz (default: 20)")
    parser.add_argument("--ports", type=int, nargs="+", choices=PORTS, default=PORTS, metavar="N",
                        help="measure only these ports (default: 1 to 16)")
    parser.add_argument("--data", type=Path, default=Path(DATA), help="folder with the table")
    args = parser.parse_args()
    capture = Capture()
    if (todo := missing(capture)) is not None:
        raise SystemExit(todo)
    free_card()
    subprocess.run(["iw", "reg", "set", REGION], check=True)
    channel = Channel("2.4" if args.channel <= 14 else "5", args.channel, args.width)
    try:
        with HeadLink() as head:
            run_test(head, capture, args.address.lower(), channel, args.ports, args.data / TABLE)
    except HeadError as error:
        raise SystemExit(f"Pico와 이야기할 수 없습니다. USB 케이블을 보세요. ({error})") from None
    except CaptureError as error:
        raise SystemExit(f"{error}") from None
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("\n멈췄습니다. 표에는 아무것도 적지 않았습니다.") from None


if __name__ == "__main__":
    main()
