"""One of the three processes behind estimator.py: calculates for one pose of the head.

It is started by estimator.py and talks to it over its standard input and output. While nothing is asked, it prepares
the models for the spot where the receiver stands. Ends when the input is closed.
"""
import contextlib
import os
import pickle
import select
import struct

_LENGTH = struct.Struct("<Q")


def send(file, message):
    content = pickle.dumps(message, pickle.HIGHEST_PROTOCOL)
    file.write(_LENGTH.pack(len(content)) + content)
    file.flush()


def receive(file):
    """The next message. None: the other side is gone."""
    head = _read(file, _LENGTH.size)
    content = head and _read(file, _LENGTH.unpack(head)[0])
    return pickle.loads(content) if content else None


def _read(file, count):
    content = b""
    while len(content) < count:
        part = file.read(count - len(content))
        if not part:
            return None
        content += part
    return content


def main():
    requests, answers = os.fdopen(0, "rb", buffering=0), os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)                                   # whatever else is printed must not get between the answers
    os.nice(5)                                      # the recording and the answers to the phone go first
    with contextlib.suppress(OSError):              # only one core
        os.sched_setaffinity(0, range(1, os.cpu_count()))       # core 0 belongs to the interrupts of the card

    from .locate import PoseModel                   # after the settings above: numpy looks at the cores when it loads

    model, busy = None, False
    while True:
        if busy and not select.select([requests], [], [], 0)[0]:
            busy = model.prepare_next()
            continue
        message = receive(requests)
        if message is None:
            return
        what, arguments = message
        if what == "room":
            *arguments, options = arguments
            model = PoseModel(*arguments, **options)
        elif what == "prepare":
            model.prepare(*arguments)
            busy = True
        else:
            try:
                answer = getattr(model, what)(*arguments)
            except Exception as error:              # a recording that cannot be calculated must not end the process
                answer = error
            send(answers, answer)


if __name__ == "__main__":
    main()
