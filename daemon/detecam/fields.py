"""Takes the fields out of a request and says, in words for the app's developer, which one is wrong."""
import math

from .contract import ApiError

LONGEST_LIST = 2000                 # more planes, tops, or desks than any room has
FARTHEST = 1000.0                   # m; no coordinate of a room is larger


def bad(message):
    return ApiError("bad_request", message)


def take(body, name):
    if name not in body:
        raise bad(f"{name} 필드가 없습니다")
    return body[name]


def number(body, name, low=-math.inf, high=math.inf):
    value = take(body, name)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise bad(f"{name}: 숫자여야 합니다")
    if not low <= value <= high:
        raise bad(f"{name}: {low:g}에서 {high:g} 사이여야 합니다")
    return float(value)


def whole(body, name, low=1, high=2 ** 53):
    value = take(body, name)
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise bad(f"{name}: {low} 이상의 정수여야 합니다")
    return value


def text(body, name, longest=200):
    value = take(body, name)
    if not isinstance(value, str) or not 0 < len(value) <= longest:
        raise bad(f"{name}: 글이어야 합니다")
    return value


def choice(body, name, allowed):
    value = take(body, name)
    if value not in allowed:
        raise bad(f"{name}: {', '.join(allowed)} 가운데 하나여야 합니다")
    return value


def record(body, name):
    value = take(body, name)
    if not isinstance(value, dict):
        raise bad(f"{name}: 객체여야 합니다")
    return value


def records(body, name):
    """A list of objects. A field that is missing counts as an empty list."""
    value = body.get(name, [])
    if not isinstance(value, list) or len(value) > LONGEST_LIST or not all(isinstance(item, dict) for item in value):
        raise bad(f"{name}: 객체의 목록이어야 합니다")
    return value


def triple(body, name, low=-FARTHEST, high=FARTHEST):
    return _triple(take(body, name), name, low, high)


def triples(body, name, fewest):
    value = take(body, name)
    if not isinstance(value, list) or not fewest <= len(value) <= LONGEST_LIST:
        raise bad(f"{name}: 점이 {fewest}개 이상이어야 합니다")
    return [_triple(item, name, -FARTHEST, FARTHEST) for item in value]


def place(body):
    """The fields x, y, z."""
    return tuple(number(body, axis, -FARTHEST, FARTHEST) for axis in "xyz")


def _triple(value, name, low, high):
    if not isinstance(value, list) or len(value) != 3:
        raise bad(f"{name}: 숫자 세 개여야 합니다")
    return tuple(number({name: item}, name, low, high) for item in value)
