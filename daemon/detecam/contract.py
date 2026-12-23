"""Names and numbers that the phone and the receiver have agreed on.

The agreement is in the app repository: docs/앱_수신기_API_계약.md (order, fragments, errors) and docs/앱_수신기_API_필드.md
(the fields of every message). Whoever changes a value here changes it there too.
"""
SERVICE_UUID = "c26f9a51-8a82-4917-914d-1773758351cb"
REQUEST_UUID = "a3bbace2-3c83-4253-8230-15d6bcb03559"       # the phone writes its requests to this characteristic
ANSWER_UUID = "b035f800-4984-40b8-a11c-3ae104c1562b"        # the receiver notifies its answers from this one

LARGEST_ANSWER = 64_000                                     # bytes of JSON
LARGEST_MODEL = 512_000                                     # bytes of the model file
LARGEST_REQUEST = LARGEST_MODEL * 4 // 3 + 1_000            # the model travels as base64 inside JSON

ACK_WAIT_S = 3.0                    # the measurement begins this long after the answer if the phone does not confirm it
SHORTEST_LIMIT_S = 40               # max_s is twice expected_s, but never shorter than this
OFF_AFTER_S = 20                    # how long the computer needs to shut down

SPACES = ("exam", "lodging", "toilet", "changing", "bath")
PLANES = ("wall", "ceiling", "floor")
SPOT_KINDS = ("furniture", "wall_mount")
SURFACES = ("dielectric", "metal")
STIMULI = ("light", "motion")
FAIL_REASONS = ("no_signal", "few_packets", "head_stuck", "undervoltage", "compute", "internal")
MOST_DESKS = 8                      # suspect desks in a result
MOST_DEVICES = 120                  # in one answer (about 450 bytes each); the least camera-like ones are left out


class ApiError(Exception):
    """An answer that says why a request was refused. `name` is what the app acts on, `message` is for people."""

    NAMES = ("unknown_path", "bad_pin", "bad_request", "busy", "not_found", "too_large", "internal")

    def __init__(self, name, message):
        assert name in self.NAMES
        super().__init__(message)
        self.name = name

    def body(self):
        return {"error": self.name, "message": str(self)}
