"""Unit tests for the FountainSolver and XOR reassembly logic in receiver.py."""

import base64
import os
import sys
import unittest
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from receiver import FountainSolver, xor_bytes


class TestFountainSolver(unittest.TestCase):
    def test_xor_bytes_min_length(self) -> None:
        self.assertEqual(xor_bytes(b"\x0f\xf0\xaa", b"\xf0\x0f"), b"\xff\xff")

    def test_cascading_ripple_peeling_roundtrip(self) -> None:
        # Deterministic high-entropy payload so zlib produces >= 6 chunks
        original = bytes((i * i * 31 + i * 17 + 13) % 256 for i in range(400))
        compressed = zlib.compress(original, level=6)
        b64_str = base64.b64encode(compressed).decode("ascii")

        chunk_size = 50
        chunks = [b64_str[i : i + chunk_size] for i in range(0, len(b64_str), chunk_size)]
        total_k = len(chunks)
        self.assertGreaterEqual(total_k, 4)

        solver = FountainSolver(total_k)

        # Feed degree-2 chained equations first: (0^1), (1^2), (2^3), ...
        # Note: final chunk may be shorter; keep equal-length XOR chunks for chained equations
        # and solve the last (possibly shorter) chunk directly as degree-1.
        for i in range(total_k - 2):
            xored = xor_bytes(chunks[i].encode("latin1"), chunks[i + 1].encode("latin1"))
            solver.add_packet({i, i + 1}, xored)

        self.assertFalse(solver.is_complete())

        # Solve last chunk directly, then trigger full cascade by giving chunk 0!
        solver.add_packet({total_k - 1}, chunks[total_k - 1].encode("latin1"))
        solver.add_packet({0}, chunks[0].encode("latin1"))

        self.assertTrue(solver.is_complete())
        assembled_b64 = "".join(solver.solved[i] for i in range(total_k))
        recovered = zlib.decompress(base64.b64decode(assembled_b64))
        self.assertEqual(recovered, original)


if __name__ == "__main__":
    unittest.main()
