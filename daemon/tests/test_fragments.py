"""Messages cut into fragments and joined again (contract, section 3)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from detecam.fragments import (ACK, ALERT, ERROR, LAST, FragmentError, Joiner, TooLarge, ack,  # noqa: E402
                               longest_fragment, split)


def join(joiner, fragments):
    """What comes out after each fragment."""
    return [joiner.add(fragment) for fragment in fragments]


class Split(unittest.TestCase):
    def test_headers_of_the_contract(self):
        fragments = split(7, b"x" * 45, longest_fragment(23))
        self.assertEqual([f[:4].hex(" ") for f in fragments], ["07 00 00 00", "07 00 01 00", "07 00 02 01"])
        self.assertEqual(ack(7).hex(" "), "07 00 00 04")

    def test_no_fragment_is_longer_than_the_connection_allows(self):
        for mtu, longest in ((23, 20), (247, 244), (515, 512), (517, 512)):
            with self.subTest(mtu=mtu):
                self.assertEqual(longest_fragment(mtu), longest)
                self.assertEqual({len(f) for f in split(1, b"x" * 5000, longest)[:-1]}, {longest})

    def test_an_empty_message_is_one_fragment(self):
        self.assertEqual(split(3, b"", 20), [bytes([3, 0, 0, LAST])])

    def test_every_fragment_of_an_error_carries_the_flag(self):
        self.assertEqual([f[3] for f in split(3, b"x" * 40, 20, ERROR)], [ERROR, ERROR, ERROR | LAST])

    def test_the_fragment_number_has_two_bytes(self):
        fragments = split(1, b"x" * 16 * 300, 20)
        self.assertEqual(fragments[299][:4].hex(" "), "01 01 2b 01")


class Join(unittest.TestCase):
    def setUp(self):
        self.joiner = Joiner(largest=1000)

    def test_messages_come_out_whole(self):
        for number, payload in ((1, b""), (2, b"short"), (255, bytes(range(256)) * 3)):
            with self.subTest(number=number):
                *none, message = join(self.joiner, split(number, payload, 20))
                self.assertEqual((set(none) or {None}, message), ({None}, (number, LAST, payload)))

    def test_an_ack_may_come_at_any_time(self):
        first, second = split(4, b"x" * 20, 20)
        self.assertIsNone(self.joiner.add(first))
        self.assertEqual(self.joiner.add(ack(3)), (3, ACK, b""))
        self.assertEqual(self.joiner.add(second), (4, LAST, b"x" * 20))

    def test_a_missing_fragment_is_reported_once(self):
        fragments = split(5, b"x" * 100, 20)
        self.joiner.add(fragments[0])
        with self.assertRaises(FragmentError) as lost:
            self.joiner.add(fragments[2])
        self.assertEqual(lost.exception.number, 5)
        self.assertEqual(join(self.joiner, fragments[3:]), [None] * len(fragments[3:]))
        self.assertEqual(self.joiner.add(split(6, b"next", 20)[0]), (6, LAST, b"next"))

    def test_fragments_in_the_wrong_order_are_refused(self):
        first, second, third = split(5, b"x" * 45, 20)
        self.joiner.add(first)
        self.joiner.add(second)
        with self.assertRaises(FragmentError):
            self.joiner.add(second)
        self.assertIsNone(self.joiner.add(third))

    def test_a_message_that_begins_in_the_middle_is_refused(self):
        with self.assertRaises(FragmentError):
            self.joiner.add(split(5, b"x" * 45, 20)[1])

    def test_a_new_message_replaces_an_unfinished_one(self):
        self.joiner.add(split(5, b"x" * 45, 20)[0])
        self.assertEqual(self.joiner.add(split(6, b"next", 20)[0]), (6, LAST, b"next"))

    def test_the_same_number_can_be_used_again_after_it_was_refused(self):
        fragments = split(5, b"x" * 45, 20)
        with self.assertRaises(FragmentError):
            self.joiner.add(fragments[1])
        self.assertEqual(join(self.joiner, fragments)[-1], (5, LAST, b"x" * 45))

    def test_too_large(self):
        self.assertIsNotNone(join(self.joiner, split(8, b"x" * 1000, 104))[-1])
        fragments = split(8, b"x" * 1001, 104)
        self.assertEqual(join(self.joiner, fragments[:-1]), [None] * (len(fragments) - 1))
        with self.assertRaises(TooLarge) as refused:
            self.joiner.add(fragments[-1])
        self.assertEqual(refused.exception.number, 8)

    def test_what_follows_a_message_that_was_too_large_is_ignored(self):
        fragments = split(8, b"x" * 1400, 104)
        with self.assertRaises(TooLarge):
            join(self.joiner, fragments[:11])
        self.assertEqual(join(self.joiner, fragments[11:]), [None] * len(fragments[11:]))

    def test_a_fragment_without_a_header(self):
        for fragment in (b"", b"\x01\x00\x00"):
            with self.subTest(fragment=fragment), self.assertRaises(FragmentError) as refused:
                self.joiner.add(fragment)
            self.assertEqual(refused.exception.number, ALERT)


if __name__ == "__main__":
    unittest.main()
