#!/usr/bin/env python3
"""Join the two PDFs that kicad-cli exports into 회로도.pdf and make the file small.

KiCad 7 writes text in the Noto Sans CJK font as filled outlines with about a hundred points per stroke, so four pages
take 8 MB. This script
  - thins the points of every outline (no edge moves by more than TOLERANCE, 0.005 mm on paper),
  - stores an outline that is used several times once and places it where it is needed,
  - takes page 1 of the first PDF and pages 2 to 4 of the second one (its index sheet is left out),
  - leaves out KiCad's pop-up scripts, and adds a title and one bookmark per page.
Lines, colours and positions stay as KiCad wrote them.

    python3 merge_schematic_pdf.py one_sheet.pdf by_function.pdf 회로도.pdf      # needs pypdf
"""
import re
import sys

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject

TOLERANCE = 2                   # in KiCad's PDF unit of 0.0001 inch = 0.00254 mm
PAGES = ("전체 회로도", "전원", "제어", "무선")
OUTLINE = re.compile(r"-?[\d.]+ -?[\d.]+ m\n(?:-?[\d.]+ -?[\d.]+ l\n){6,}f\n")
HANGUL_TEXT = re.compile(r"q [^\n]* cm BT /\w+ [\d.]+ Tf 3 Tr [\d.]+ Tz <FEFF[0-9A-F]*> Tj ET\nQ\n")    # invisible and unreadable


def thin(points):
    """Douglas-Peucker: drop the points that lie within TOLERANCE of the line between their neighbours."""
    keep, spans = {0, len(points) - 1}, [(0, len(points) - 1)]
    while spans:
        a, b = spans.pop()
        (ax, ay), (bx, by) = points[a], points[b]
        dx, dy = bx - ax, by - ay
        length = (dx * dx + dy * dy) ** 0.5
        worst, at = TOLERANCE, None
        for i in range(a + 1, b):
            x, y = points[i][0] - ax, points[i][1] - ay
            away = abs(x * dy - y * dx) / length if length else (x * x + y * y) ** 0.5
            if away > worst:
                worst, at = away, i
        if at is not None:
            keep.add(at)
            spans += [(a, at), (at, b)]
    return [points[i] for i in sorted(keep)]


class Outlines:
    """Outlines met so far. Two outlines are the same when no point differs by more than TOLERANCE."""

    def __init__(self):
        self.by_length, self.shapes, self.uses = {}, [], []

    def index(self, shape):
        same_length = self.by_length.setdefault(len(shape), [])
        for k in same_length:
            if all(abs(x - u) <= TOLERANCE and abs(y - v) <= TOLERANCE for (x, y), (u, v) in zip(shape, self.shapes[k])):
                return k
        self.shapes.append(shape)
        self.uses.append(0)
        same_length.append(len(self.shapes) - 1)
        return len(self.shapes) - 1


def path(points):
    return "".join("%d %d %s\n" % (round(x), round(y), "l" if i else "m") for i, (x, y) in enumerate(points)) + "f\n"


def collect(content, outlines):
    """Cut a page into text pieces and placed outlines (number, x, y)."""
    pieces, end = [], 0
    content = HANGUL_TEXT.sub("", content)
    for match in OUTLINE.finditer(content):
        points = [tuple(map(float, line.split()[:2])) for line in match.group(0).split("\n")[:-2]]
        x0, y0 = points[0]
        k = outlines.index([(x - x0, y - y0) for x, y in points])
        outlines.uses[k] += 1
        pieces += [content[end:match.start()], (k, x0, y0)]
        end = match.end()
    return pieces + [content[end:]]


def stream(text, entries=()):
    data = DecodedStreamObject()
    data.set_data(text.encode("latin-1"))
    data.update({NameObject(key): value for key, value in entries})
    return data.flate_encode(9)


def main():
    one_sheet, by_function, target = sys.argv[1:4]
    sources = [PdfReader(one_sheet).pages[0]] + list(PdfReader(by_function).pages[1:4])
    outlines, writer = Outlines(), PdfWriter()
    cut = [collect(page.get_contents().get_data().decode("latin-1"), outlines) for page in sources]
    thinned = [thin(shape) for shape in outlines.shapes]
    forms = {}
    for k, shape in enumerate(thinned):
        if outlines.uses[k] > 1:
            xs, ys = [x for x, _ in shape], [y for _, y in shape]
            corners = [round(min(xs)) - 1, round(min(ys)) - 1, round(max(xs)) + 1, round(max(ys)) + 1]
            forms[k] = writer._add_object(stream(path(shape), [
                ("/Type", NameObject("/XObject")), ("/Subtype", NameObject("/Form")),
                ("/BBox", ArrayObject(NumberObject(v) for v in corners))]))
    for source, pieces, name in zip(sources, cut, PAGES):
        text, used = [], DictionaryObject()
        for piece in pieces:
            if isinstance(piece, str):
                text.append(piece)
            elif piece[0] in forms:
                k, x, y = piece
                text.append("q 1 0 0 1 %d %d cm /o%d Do Q\n" % (round(x), round(y), k))
                used[NameObject("/o%d" % k)] = forms[k]
            else:
                k, x, y = piece
                text.append(path([(x + u, y + v) for u, v in thinned[k]]))
        page = writer.add_blank_page(source.mediabox.width, source.mediabox.height)
        page[NameObject("/Contents")] = writer._add_object(stream("".join(text)))
        fonts = source["/Resources"]["/Font"].get_object().clone(writer)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts, NameObject("/XObject"): used})
        writer.add_outline_item(name, len(writer.pages) - 1)
    writer.add_metadata({"/Title": "DeteCam 수신기 회로도"})
    writer.write(target)


if __name__ == "__main__":
    main()
