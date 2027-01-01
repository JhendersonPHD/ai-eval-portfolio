"""Targeted tests for table_sort_spec — deterministic benchmark sorting."""
import unittest

import table_sort_spec as ts


class TestCoerceNumber(unittest.TestCase):
    def test_plain_types(self):
        self.assertEqual(ts.coerce_number(3), 3.0)
        self.assertEqual(ts.coerce_number(2.5), 2.5)
        self.assertIsNone(ts.coerce_number(float("nan")))
        self.assertEqual(ts.coerce_number(True), 1.0)

    def test_formatted_strings(self):
        self.assertEqual(ts.coerce_number("1,234"), 1234.0)
        self.assertEqual(ts.coerce_number("45.2%"), 45.2)
        self.assertEqual(ts.coerce_number(" 3 "), 3.0)
        self.assertEqual(ts.coerce_number("1e3"), 1000.0)
        self.assertEqual(ts.coerce_number("-2.5"), -2.5)
        self.assertEqual(ts.coerce_number("+.5"), 0.5)
        self.assertEqual(ts.coerce_number("1,234,567.89"), 1234567.89)
        self.assertEqual(ts.coerce_number("1.5E+2"), 150.0)

    def test_non_numbers(self):
        for bad in ("top", "", "1,23", "12,34,567", "1_000",
                    "$9", "9.9.9", None, [1], "1 2"):
            self.assertIsNone(ts.coerce_number(bad), bad)

    def test_group_shape_enforced(self):
        self.assertIsNone(ts.coerce_number("1,2345"))
        self.assertEqual(ts.coerce_number("123,456"), 123456.0)


class TestIsMissing(unittest.TestCase):
    def test_sentinels(self):
        for v in (None, "", "  ", "n/a", "N/A", "na", "-", "\u2013",
                  "\u2014", "null", "None", "nan", "NaN", "--"):
            self.assertTrue(ts.is_missing(v), repr(v))

    def test_nan_float(self):
        self.assertTrue(ts.is_missing(float("nan")))

    def test_present_values(self):
        for v in (0, 0.0, "0", "top", False, "n/a app"):
            self.assertFalse(ts.is_missing(v), repr(v))


class TestSortRowsNumeric(unittest.TestCase):
    def test_numeric_not_lexicographic(self):
        rows = [{"s": "1,234"}, {"s": "89"}, {"s": "9"}]
        self.assertEqual([r["s"] for r in ts.sort_rows(rows, "s")],
                         ["9", "89", "1,234"])

    def test_percent_and_exponent_sort_numeric(self):
        rows = [{"s": "1e2"}, {"s": "3.5%"}, {"s": "50"}]
        self.assertEqual([r["s"] for r in ts.sort_rows(rows, "s")],
                         ["3.5%", "50", "1e2"])

    def test_reverse(self):
        rows = [{"n": 1}, {"n": 3}, {"n": 2}]
        self.assertEqual([r["n"] for r in
                          ts.sort_rows(rows, "n", reverse=True)], [3, 2, 1])

    def test_auto_falls_back_to_string_when_any_nonnumeric(self):
        rows = [{"s": "10"}, {"s": "top"}, {"s": "2"}]
        out = [r["s"] for r in ts.sort_rows(rows, "s")]
        self.assertEqual(out, ["10", "2", "top"])  # string order

    def test_explicit_dtype_overrides_auto(self):
        rows = [{"s": "10"}, {"s": "top"}, {"s": "2"}]
        out = [r["s"] for r in ts.sort_rows(rows, "s", dtype="number")]
        self.assertEqual(out, ["2", "10", "top"])  # "top" coerces None last


class TestMissingPlacement(unittest.TestCase):
    ROWS = [{"n": 2}, {"n": None}, {"n": 1}, {"n": "n/a"}]

    def test_last_default_ascending(self):
        out = ts.sort_rows(self.ROWS, "n")
        self.assertEqual([r["n"] for r in out][:2], [1, 2])
        self.assertTrue(all(ts.is_missing(r["n"]) for r in out[2:]))

    def test_last_stays_last_when_reversed(self):
        out = ts.sort_rows(self.ROWS, "n", reverse=True)
        self.assertEqual([r["n"] for r in out][:2], [2, 1])
        self.assertTrue(all(ts.is_missing(r["n"]) for r in out[2:]))

    def test_first_stays_first_when_reversed(self):
        out = ts.sort_rows(self.ROWS, "n", missing="first", reverse=True)
        self.assertTrue(all(ts.is_missing(r["n"]) for r in out[:2]))
        self.assertEqual([r["n"] for r in out[2:]], [2, 1])

    def test_drop_removes(self):
        out = ts.sort_rows(self.ROWS, "n", missing="drop")
        self.assertEqual([r["n"] for r in out], [1, 2])

    def test_raise_refuses(self):
        with self.assertRaises(ts.SortError):
            ts.sort_rows(self.ROWS, "n", missing="raise")

    def test_all_missing_first_is_stable(self):
        rows = [{"n": None, "i": 0}, {"n": "n/a", "i": 1}]
        out = ts.sort_rows(rows, "n", missing="first")
        self.assertEqual([r["i"] for r in out], [0, 1])


class TestTieBreakers(unittest.TestCase):
    def test_tie_breaker_priority_order(self):
        rows = [{"m": 90, "name": "zeta"}, {"m": 90, "name": "alpha"},
                {"m": 95, "name": "mid"}]
        out = ts.sort_rows(rows, "m", tie_breakers=("name",))
        self.assertEqual([r["name"] for r in out], ["alpha", "zeta", "mid"])

    def test_no_tie_breaker_keeps_input_order(self):
        rows = [{"m": 1, "id": i} for i in range(5)]
        out = ts.sort_rows(rows, "m")
        self.assertEqual([r["id"] for r in out], [0, 1, 2, 3, 4])

    def test_deterministic_repeat_runs(self):
        rows = [{"m": 2, "a": "x"}, {"m": 2, "a": "x"}, {"m": 1, "a": "y"}]
        first = ts.sort_rows(rows, "m")
        for _ in range(3):
            self.assertEqual(ts.sort_rows(rows, "m"), first)

    def test_index_tiebreaker_survives_identical_rows(self):
        rows = [{"m": 5}, {"m": 5}, {"m": 5}]
        a, b = ts.sort_rows(rows, "m"), ts.sort_rows(rows, "m")
        self.assertEqual(a, b)
        self.assertEqual([id(x) for x in a], [id(x) for x in b])

    def test_string_cmp_casefold_then_case(self):
        rows = [{"s": "Beta"}, {"s": "apple"}, {"s": "Apple"}]
        out = [r["s"] for r in ts.sort_rows(rows, "s")]
        self.assertEqual(out, ["Apple", "apple", "Beta"])


class TestSortBySpecs(unittest.TestCase):
    def test_per_spec_direction(self):
        rows = [{"team": "a", "score": 9}, {"team": "a", "score": 7},
                {"team": "b", "score": 8}]
        specs = [ts.ColumnSort("team"), ts.ColumnSort("score",
                                                      reverse=True)]
        out = ts.sort_by_specs(rows, specs)
        self.assertEqual([(r["team"], r["score"]) for r in out],
                         [("a", 9), ("a", 7), ("b", 8)])

    def test_missing_scope_physical_under_reverse(self):
        rows = [{"x": None, "y": 1}, {"x": 5, "y": 1}, {"x": 3, "y": 0}]
        specs = [ts.ColumnSort("y"), ts.ColumnSort("x", reverse=True,
                                                   missing="last")]
        out = ts.sort_by_specs(rows, specs)
        # primary y ascending first: y=0 (x=3), then y=1 group where x
        # desc places 5 before the physically-last None
        self.assertEqual([r["x"] for r in out], [3, 5, None])

    def test_ties_tied_on_missing_first_advance_spec(self):
        rows = [{"a": None, "b": 2}, {"a": None, "b": 1}]
        specs = [ts.ColumnSort("a", missing="first"),
                 ts.ColumnSort("b")]
        out = ts.sort_by_specs(rows, specs)
        self.assertEqual([r["b"] for r in out], [1, 2])

    def test_drop_only_drops_for_its_spec_column(self):
        rows = [{"a": None, "b": 1}, {"a": 2, "b": None}, {"a": 1, "b": 3}]
        specs = [ts.ColumnSort("a", missing="drop"), ts.ColumnSort("b")]
        out = ts.sort_by_specs(rows, specs)
        self.assertEqual(len(out), 2)
        self.assertNotIn(None, [r["a"] for r in out])


class TestInputContract(unittest.TestCase):
    def test_input_rows_never_mutated(self):
        rows = [{"n": 2}, {"n": 1}]
        snapshot = [dict(r) for r in rows]
        order_before = [id(r) for r in rows]
        ts.sort_rows(rows, "n")
        self.assertEqual(rows, snapshot)
        self.assertEqual([id(r) for r in rows], order_before)

    def test_result_is_new_list_same_row_objects(self):
        rows = [{"n": 2}, {"n": 1}]
        out = ts.sort_rows(rows, "n")
        self.assertIsNot(out, rows)
        self.assertIs(out[0], rows[1])

    def test_empty_rows_ok(self):
        self.assertEqual(ts.sort_rows([], "n"), [])

    def test_sorterror_variants(self):
        with self.assertRaises(ts.SortError):
            ts.sort_rows([{"a": 1}], "missing_col")
        with self.assertRaises(ts.SortError):
            ts.sort_rows([1], "a")
        with self.assertRaises(ts.SortError):
            ts.sort_rows({"a": 1}, "a")
        with self.assertRaises(ts.SortError):
            ts.sort_rows([], "a", missing="sideways")
        with self.assertRaises(ts.SortError):
            ts.sort_rows([], "a", dtype="date")
        with self.assertRaises(ts.SortError):
            ts.ColumnSort("")
        with self.assertRaises(ts.SortError):
            ts.sort_rows([], "   ")

    def test_sorterror_is_valueerror(self):
        self.assertTrue(issubclass(ts.SortError, ValueError))

    def test_missing_key_raises_even_with_default_get(self):
        rows = [{"a": 1, "b": 1}]
        with self.assertRaises(ts.SortError):
            ts.sort_rows(rows, "a", tie_breakers=("ghost",))


class TestColumnSortDataclass(unittest.TestCase):
    def test_frozen_defaults(self):
        s = ts.ColumnSort("score")
        self.assertEqual((s.column, s.dtype, s.missing, s.reverse),
                         ("score", "auto", "last", False))
        with self.assertRaises(Exception):
            s.column = "other"


class TestEndToEnd(unittest.TestCase):
    def test_benchmark_table_shape(self):
        rows = [
            {"model": "beta", "acc": "91.2%", "lat": "1,204"},
            {"model": "alpha", "acc": "n/a", "lat": "88"},
            {"model": "gamma", "acc": "91.2%", "lat": None},
            {"model": "Alpha", "acc": "95%", "lat": "900"},
        ]
        out = ts.sort_rows(rows, "acc", reverse=True,
                           tie_breakers=("model",))
        self.assertEqual([r["model"] for r in out],
                         ["Alpha", "beta", "gamma", "alpha"])
        self.assertEqual(out[0]["acc"], "95%")

    def test_bool_not_miscounted_as_string_dtype(self):
        rows = [{"f": True}, {"f": False}]
        out = [r["f"] for r in ts.sort_rows(rows, "f")]
        self.assertEqual(out, [False, True])


if __name__ == "__main__":
    unittest.main()
