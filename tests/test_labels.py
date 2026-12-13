import unittest

from mitbih_arrhythmia.config import aami_group, binary_label
from mitbih_arrhythmia.dataset import subject_id_for_record


class LabelMappingTests(unittest.TestCase):
    def test_normal_group(self):
        for symbol in ("N", "L", "R", "e", "j"):
            self.assertEqual(aami_group(symbol), "N")
            self.assertEqual(binary_label(symbol), 0)

    def test_abnormal_groups(self):
        for symbol in ("A", "S", "J", "V", "E", "F", "/", "f", "Q"):
            self.assertIsNotNone(aami_group(symbol))
            self.assertEqual(binary_label(symbol), 1)

    def test_non_beat_markers_are_excluded(self):
        for symbol in ("+", "~", "!", '"'):
            self.assertIsNone(binary_label(symbol))

    def test_dual_record_subject_is_grouped(self):
        self.assertEqual(
            subject_id_for_record("201"),
            subject_id_for_record("202"),
        )
        self.assertNotEqual(
            subject_id_for_record("200"),
            subject_id_for_record("201"),
        )


if __name__ == "__main__":
    unittest.main()

