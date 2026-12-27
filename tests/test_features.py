import unittest

import numpy as np
import pandas as pd

from mitbih_arrhythmia.features import (
    _record_relative_features,
    _template_similarity_features,
)
from mitbih_arrhythmia.modeling import feature_columns


class FeatureEngineeringTests(unittest.TestCase):
    def test_identical_beats_match_template(self):
        beat = np.linspace(-1.0, 1.0, 20)
        segments = np.stack(
            [
                np.stack([beat, beat * 0.5], axis=1),
                np.stack([beat, beat * 0.5], axis=1),
            ]
        )
        features = _template_similarity_features(segments)
        np.testing.assert_allclose(
            features["lead1_template_correlation"],
            [1.0, 1.0],
            atol=1e-12,
        )
        np.testing.assert_allclose(
            features["lead1_template_rmse"],
            [0.0, 0.0],
            atol=1e-12,
        )

    def test_record_relative_features_preserve_shape(self):
        features = pd.DataFrame(
            {
                "a": [1.0, 2.0, 3.0],
                "b": [5.0, 5.0, 5.0],
            }
        )
        relative = _record_relative_features(features)
        self.assertEqual(relative.shape, features.shape)
        self.assertEqual(list(relative.columns), ["a__record_z", "b__record_z"])
        np.testing.assert_allclose(relative["b__record_z"], [0.0, 0.0, 0.0])

    def test_model_feature_views(self):
        table = pd.DataFrame(
            columns=[
                "record",
                "lead1_mean",
                "lead1_mean__record_z",
            ]
        )
        self.assertEqual(feature_columns(table, "raw"), ["lead1_mean"])
        self.assertEqual(
            feature_columns(table, "relative"),
            ["lead1_mean__record_z"],
        )
        self.assertEqual(
            feature_columns(table, "all"),
            ["lead1_mean", "lead1_mean__record_z"],
        )


if __name__ == "__main__":
    unittest.main()
