"""Targeted tests for svg_a11y_attrs — the inline-SVG a11y validator."""
import unittest

import svg_a11y_attrs as ax


def codes(markup):
    return [f["code"] for f in ax.audit_svg(markup)]


def codes_for(markup, svg_index):
    return [f["code"] for f in ax.audit_svg(markup)
            if f["svg_index"] == svg_index]


class TestCleanGraphics(unittest.TestCase):
    def test_role_label_viewbox_is_clean(self):
        m = ('<svg role="img" aria-label="Pass rate by model" '
             'viewBox="0 0 640 360"><rect width="4" height="4"/></svg>')
        self.assertEqual(ax.audit_svg(m), [])
        self.assertTrue(ax.is_clean(m))

    def test_nonempty_first_title_counts_as_name(self):
        m = ('<svg role="img" viewBox="0 0 10 10">'
             '<title>Latency distribution</title><circle r="1"/></svg>')
        self.assertEqual(ax.audit_svg(m), [])

    def test_aria_labelledby_counts_as_name(self):
        m = ('<svg role="img" aria-labelledby="t9" '
             'viewBox="0 0 10 10"><title id="t9">ROC curve</title></svg>')
        self.assertEqual(ax.audit_svg(m), [])

    def test_fixed_size_icon_needs_no_viewbox(self):
        m = '<svg role="img" aria-label="check" width="16" height="16"></svg>'
        self.assertEqual(ax.audit_svg(m), [])

    def test_decorative_with_viewbox_width_height_optional(self):
        m = '<svg aria-hidden="true" viewBox="0 0 8 8"><path d="M0 0"/></svg>'
        self.assertEqual(ax.audit_svg(m), [])

    def test_no_svg_at_all_is_clean(self):
        self.assertEqual(ax.audit_svg("<p>no graphics here</p>"), [])
        self.assertEqual(ax.audit_svg(""), [])
        self.assertTrue(ax.is_clean("<div/>"))

    def test_valid_alternate_roles_accepted(self):
        for role in ("graphics-document", "graphics-symbol", "img"):
            m = (f'<svg role="{role}" aria-label="x" '
                 f'viewBox="0 0 2 2"/>')
            self.assertNotIn("A8_invalid_role", codes(m), role)


class TestMissingNameAndRole(unittest.TestCase):
    def test_bare_informative_svg_flags_name_and_role(self):
        m = '<svg viewBox="0 0 10 10"><rect/></svg>'
        got = codes_for(m, 0)
        self.assertIn("A1_missing_name", got)
        self.assertIn("A2_missing_role", got)
        self.assertFalse(ax.is_clean(m))

    def test_whitespace_only_title_is_not_a_name(self):
        m = ('<svg role="img" viewBox="0 0 10 10">'
             '<title>   </title></svg>')
        got = codes(m)
        self.assertIn("A1_missing_name", got)
        self.assertIn("A6_empty_title", got)

    def test_empty_aria_label_is_not_a_name(self):
        m = '<svg role="img" aria-label="" viewBox="0 0 4 4"/>'
        self.assertIn("A1_missing_name", codes(m))

    def test_empty_aria_labelledby_is_not_a_name(self):
        m = '<svg role="img" aria-labelledby="  " viewBox="0 0 4 4"/>'
        self.assertIn("A1_missing_name", codes(m))


class TestViewBox(unittest.TestCase):
    def test_valid_separators_all_pass(self):
        for vb in ("0 0 10 10", "0,0,10,10", "0 , 0 ,10 ,10",
                   "-5 -5 10 10", "0 0 1e2 3.5"):
            m = f'<svg role="img" aria-label="x" viewBox="{vb}"/>'
            self.assertNotIn("A3_bad_viewbox", codes(m), vb)

    def test_bad_shapes_flag(self):
        for vb in ("0 0 10", "", "0 0 10 abc", "auto", "0,0",
                   "1 2 3 4 5"):
            m = f'<svg role="img" aria-label="x" viewBox="{vb}"/>'
            self.assertIn("A3_bad_viewbox", codes(m), vb)

    def test_zero_and_negative_size_flag(self):
        for vb in ("0 0 0 10", "0 0 10 0", "0 0 -5 10", "0 0 10 -1"):
            m = f'<svg role="img" aria-label="x" viewBox="{vb}"/>'
            self.assertIn("A3_bad_viewbox", codes(m), vb)

    def test_missing_viewbox_and_dimensions_flag(self):
        m = '<svg role="img" aria-label="x"><rect/></svg>'
        self.assertIn("A3_bad_viewbox", codes(m))

    def test_one_dimension_alone_not_enough(self):
        m = '<svg role="img" aria-label="x" width="100"><rect/></svg>'
        self.assertIn("A3_bad_viewbox", codes(m))

    def test_percentage_dimensions_satisfy_pair_rule(self):
        m = ('<svg role="img" aria-label="x" width="100%" '
             'height="50%"><rect/></svg>')
        self.assertNotIn("A3_bad_viewbox", codes(m))


class TestDecorativeContradiction(unittest.TestCase):
    def test_aria_hidden_with_label_flags(self):
        m = ('<svg aria-hidden="true" aria-label="oops" '
             'viewBox="0 0 2 2"/>')
        got = codes(m)
        self.assertIn("A4_hidden_but_named", got)
        self.assertFalse(ax.is_clean(m))

    def test_aria_hidden_with_title_flags(self):
        m = ('<svg aria-hidden="true" viewBox="0 0 2 2">'
             '<title>oops</title></svg>')
        self.assertIn("A4_hidden_but_named", codes(m))

    def test_role_presentation_with_label_flags(self):
        m = ('<svg role="presentation" aria-label="oops" '
             'viewBox="0 0 2 2"/>')
        self.assertIn("A4_hidden_but_named", codes(m))

    def test_decorative_requires_no_role_no_viewbox_checks(self):
        m = '<svg aria-hidden="true"><path d="M0 0"/></svg>'
        got = codes(m)
        self.assertNotIn("A1_missing_name", got)
        self.assertNotIn("A2_missing_role", got)
        self.assertNotIn("A3_bad_viewbox", got)

    def test_aria_hidden_false_is_not_decorative(self):
        m = '<svg aria-hidden="false" viewBox="0 0 2 2"/>'
        self.assertIn("A1_missing_name", codes(m))


class TestRoleValidity(unittest.TestCase):
    def test_invalid_role_flags_but_rest_still_checked(self):
        m = '<svg role="banner" aria-label="x" viewBox="0 0 2 2"/>'
        self.assertIn("A8_invalid_role", codes(m))

    def test_role_case_and_padding_tolerated(self):
        m = '<svg role=" IMG " aria-label="x" viewBox="0 0 2 2"/>'
        self.assertNotIn("A8_invalid_role", codes(m))


class TestTitleOrderAndDuplicates(unittest.TestCase):
    def test_title_after_other_elements_advisory(self):
        m = ('<svg role="img" viewBox="0 0 9 9"><rect/><path/>'
             '<title>late</title></svg>')
        got = ax.audit_svg(m)
        self.assertEqual([f["code"] for f in got], ["A5_title_not_first"])
        self.assertEqual(got[0]["severity"], "advisory")
        self.assertTrue(ax.is_clean(m))  # advisory never gates

    def test_comment_before_title_still_first(self):
        m = ('<svg role="img" viewBox="0 0 9 9"><!-- chart -->'
             '<title>ok</title></svg>')
        self.assertEqual(ax.audit_svg(m), [])

    def test_duplicate_titles_advisory(self):
        m = ('<svg role="img" viewBox="0 0 9 9"><title>a</title>'
             '<title>b</title></svg>')
        got = ax.audit_svg(m)
        self.assertIn("A7_duplicate_title", [f["code"] for f in got])
        self.assertTrue(all(f["severity"] == "advisory" for f in got))

    def test_nested_non_child_title_not_counted(self):
        m = ('<svg role="img" viewBox="0 0 9 9"><title>real</title>'
             '<g><title>inner</title></g></svg>')
        self.assertNotIn("A7_duplicate_title", codes(m))


class TestMultipleAndNestedSvg(unittest.TestCase):
    def test_document_order_indexing(self):
        m = ('<svg viewBox="0 0 2 2"><rect/></svg>'
             '<p>text</p>'
             '<svg role="img" aria-label="fine" viewBox="0 0 2 2"/>')
        fs = ax.audit_svg(m)
        self.assertEqual({f["svg_index"] for f in fs}, {0})

    def test_nested_svg_gets_own_index(self):
        m = ('<svg role="img" aria-label="outer" viewBox="0 0 20 20">'
             '<svg aria-label="inner"><rect/></svg></svg>')
        fs = ax.audit_svg(m)
        # outer fully valid -> only the nested root is judged
        self.assertEqual({f["svg_index"] for f in fs}, {1})
        inner = {f["code"] for f in fs if f["svg_index"] == 1}
        self.assertEqual(inner, {"A2_missing_role", "A3_bad_viewbox"})

    def test_self_closing_svg_supported(self):
        m = '<svg role="img" aria-label="dot" viewBox="0 0 2 2"/>'
        self.assertEqual(ax.audit_svg(m), [])


class TestFindingShapeAndInputContract(unittest.TestCase):
    def test_finding_keys_and_error_severity_set(self):
        m = '<svg><rect/></svg>'
        f = ax.audit_svg(m)[0]
        self.assertEqual(set(f), {"code", "severity", "svg_index", "detail"})
        self.assertEqual(f["severity"], "error")
        self.assertIsInstance(f["detail"], str)
        self.assertTrue(f["detail"])

    def test_all_error_codes_in_error_codes_set(self):
        m = ('<svg role="banner" aria-hidden="true" aria-label="x" '
             'viewBox="nope"/>')
        for f in ax.audit_svg(m):
            if f["severity"] == "error":
                self.assertIn(f["code"], ax.ERROR_CODES)

    def test_deterministic_repeat_runs(self):
        m = '<svg viewBox="0 0 5 5"><title>x</title></svg>'
        self.assertEqual(ax.audit_svg(m), ax.audit_svg(m))

    def test_type_error_on_non_str(self):
        with self.assertRaises(TypeError):
            ax.audit_svg(None)
        with self.assertRaises(TypeError):
            ax.audit_svg(b"<svg/>")

    def test_uppercase_tags_case_insensitive(self):
        m = '<SVG ROLE="img" ARIA-LABEL="x" VIEWBOX="0 0 2 2"></SVG>'
        self.assertEqual(ax.audit_svg(m), [])

    def test_single_quoted_attributes(self):
        m = "<svg role='img' aria-label='x' viewBox='0 0 2 2'/>"
        self.assertEqual(ax.audit_svg(m), [])


if __name__ == "__main__":
    unittest.main()
