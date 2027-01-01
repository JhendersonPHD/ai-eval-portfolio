"""Targeted tests for meta_card_builder — escaped OG/Twitter card dicts."""
import copy
import unittest

import meta_card_builder as mcb


def fields(**extra):
    d = {"title": "Benchmark Suite v3 Released",
         "description": "Measured pass@k across 12 open models on a "
                        "reproducible harness.",
         "url": "https://example.com/posts/bench-v3",
         "site_name": "Eval Portfolio",
         "image": "https://example.com/img/bench-v3.png",
         "image_width": 1200,
         "image_height": 630,
         "image_alt": "Bar chart of pass@k scores"}
    d.update(extra)
    return d


class TestHappyPath(unittest.TestCase):
    def test_minimal_summary_card(self):
        card = mcb.build_card({"title": "T", "description": "D",
                               "url": "https://e.com/x", "site_name": "S"})
        self.assertTrue(card["ok"])
        self.assertEqual(card["schema"], mcb.SCHEMA)
        self.assertEqual(card["twitter"]["twitter:card"], "summary")
        self.assertNotIn("og:image", card["og"])
        self.assertNotIn("twitter:image", card["twitter"])
        self.assertEqual(card["warnings"], [])

    def test_image_infers_large_card(self):
        card = mcb.build_card(fields())
        self.assertEqual(card["twitter"]["twitter:card"], "summary_large_image")
        self.assertEqual(card["og"]["og:image"], fields()["image"])
        self.assertEqual(card["og"]["og:image:width"], "1200")
        self.assertEqual(card["og"]["og:image:height"], "630")
        self.assertEqual(card["og"]["og:type"], "website")

    def test_key_order_stable(self):
        first = mcb.build_card(fields())
        second = mcb.build_card(fields())
        self.assertEqual(list(first["og"]), list(second["og"]))
        self.assertEqual(list(first["twitter"]), list(second["twitter"]))
        self.assertEqual(list(first["og"])[:2], ["og:type", "og:site_name"])

    def test_deterministic_deep_equal(self):
        self.assertEqual(mcb.build_card(fields()), mcb.build_card(fields()))

    def test_handles_normalized(self):
        card = mcb.build_card(fields(twitter_site="eval_dev",
                                     twitter_creator="@Author_Name"))
        self.assertEqual(card["twitter"]["twitter:site"], "@eval_dev")
        self.assertEqual(card["twitter"]["twitter:creator"], "@Author_Name")


class TestEscaping(unittest.TestCase):
    def test_quotes_and_amp_escaped_once(self):
        card = mcb.build_card(fields(title='He said "hi" & left'))
        self.assertEqual(card["og"]["og:title"],
                         "He said &quot;hi&quot; &amp; left")
        self.assertEqual(card["twitter"]["twitter:title"],
                         "He said &quot;hi&quot; &amp; left")

    def test_angle_brackets_escaped(self):
        card = mcb.build_card(fields(description="a <b> tag & </more>"))
        self.assertNotIn("<", card["og"]["og:description"])
        self.assertIn("&lt;b&gt;", card["og"]["og:description"])

    def test_no_double_escape(self):
        card = mcb.build_card(fields(title="Tom & Jerry"))
        self.assertNotIn("&amp;amp;", card["og"]["og:title"])

    def test_handle_escaping_not_applied(self):
        # '@' handles carry no escapable chars by grammar; verify passthrough.
        card = mcb.build_card(fields(twitter_site="a_b1"))
        self.assertEqual(card["twitter"]["twitter:site"], "@a_b1")

    def test_url_with_amp_escaped(self):
        card = mcb.build_card(fields(url="https://e.com/p?a=1&b=2"))
        self.assertEqual(card["og"]["og:url"], "https://e.com/p?a=1&amp;b=2")


class TestLengthLaw(unittest.TestCase):
    def test_title_over_70_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(title="x" * 71))

    def test_title_exactly_70_ok(self):
        card = mcb.build_card(fields(title="x" * 70))
        self.assertEqual(card["og"]["og:title"], "x" * 70)

    def test_description_over_200_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(description="y" * 201))

    def test_description_exactly_200_ok(self):
        mcb.build_card(fields(description="y" * 200))

    def test_twitter_override_checked_against_70(self):
        with self.assertRaises(mcb.MetaCardError) as cm:
            mcb.build_card(fields(twitter_title="z" * 71))
        self.assertIn("twitter_title", str(cm.exception))

    def test_twitter_desc_override_checked(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(twitter_description="z" * 201))

    def test_soft_og_title_warning(self):
        card = mcb.build_card(fields(title="a" * 65))
        codes = [w["code"] for w in card["warnings"]]
        self.assertIn("W_TITLE_LONG", codes)

    def test_soft_desc_warning(self):
        card = mcb.build_card(fields(description="b" * 200))
        codes = [w["code"] for w in card["warnings"]]
        self.assertIn("W_DESC_LONG", codes)

    def test_override_not_applied_to_og(self):
        # twitter_title only swaps the twitter tag; og:title stays.
        card = mcb.build_card(fields(twitter_title="X-only"))
        self.assertEqual(card["og"]["og:title"], "Benchmark Suite v3 Released")
        self.assertEqual(card["twitter"]["twitter:title"], "X-only")

    def test_site_name_word_warning(self):
        card = mcb.build_card(fields(site_name="The Eval Portfolio Site Name"))
        codes = [w["code"] for w in card["warnings"]]
        self.assertIn("W_SITE_NAME_LONG", codes)

    def test_short_site_name_clean(self):
        self.assertEqual(mcb.build_card(fields())["warnings"], [])


class TestHttpsValidation(unittest.TestCase):
    def test_relative_url_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(url="/posts/x"))

    def test_http_scheme_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(url="http://e.com/x"))

    def test_schemeless_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(url="e.com/x"))

    def test_data_url_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(image="data:image/png;base64,AAAA"))

    def test_javascript_url_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(image="javascript:alert(1)"))

    def test_relative_image_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(image="/img/x.png"))

    def test_https_case_insensitive(self):
        card = mcb.build_card(fields(url="HTTPS://Example.com/X"))
        self.assertTrue(card["ok"])


class TestImageLaw(unittest.TestCase):
    def test_small_image_warns(self):
        card = mcb.build_card(fields(image_width=100, image_height=100))
        codes = [w["code"] for w in card["warnings"]]
        self.assertIn("W_IMAGE_SMALL", codes)

    def test_off_ratio_warns(self):
        card = mcb.build_card(fields(image_width=800, image_height=800))
        codes = [w["code"] for w in card["warnings"]]
        self.assertIn("W_IMAGE_RATIO", codes)
        self.assertNotIn("W_IMAGE_SMALL", codes)

    def test_1200x630_clean(self):
        card = mcb.build_card(fields())
        self.assertEqual(card["warnings"], [])

    def test_alt_missing_warns(self):
        card = mcb.build_card(
            {k: v for k, v in fields().items() if k != "image_alt"})
        codes = [w["code"] for w in card["warnings"]]
        self.assertIn("W_IMAGE_NO_ALT", codes)

    def test_zero_dim_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(image_width=0))

    def test_negative_dim_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(image_height=-5))

    def test_bool_dim_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(image_width=True))

    def test_string_dim_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(image_width="1200"))

    def test_oversize_dim_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(image_width=mcb.IMAGE_MAX_SIDE + 1))

    def test_dims_without_image_raises(self):
        f = {k: v for k, v in fields().items() if k != "image"}
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(f)

    def test_alt_without_image_raises(self):
        f = {k: v for k, v in fields().items() if k != "image"}
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(f)


class TestHandles(unittest.TestCase):
    def test_empty_handle_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(twitter_site="@"))

    def test_over_15_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(twitter_site="a" * 16))

    def test_illegal_char_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(twitter_creator="bad-name!"))

    def test_spaces_between_handles_rejected(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(twitter_site="one two"))


class TestTypeAndPublished(unittest.TestCase):
    def test_article_published_emits_both(self):
        card = mcb.build_card(fields(type="article", published="2027-01-01"))
        self.assertEqual(card["og"]["og:type"], "article")
        self.assertEqual(card["og"]["article:published_time"], "2027-01-01")

    def test_full_iso_datetime_ok(self):
        card = mcb.build_card(fields(type="article",
                                     published="2027-01-01T08:30:00Z"))
        self.assertEqual(card["og"]["article:published_time"],
                         "2027-01-01T08:30:00Z")

    def test_offset_datetime_ok(self):
        mcb.build_card(fields(type="article",
                              published="2026-12-31T22:15:30.5-05:30"))

    def test_garbage_date_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(type="article", published="yesterday"))

    def test_impossible_calendar_date_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(type="article", published="2027-02-30"))

    def test_published_on_website_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(published="2027-01-01"))

    def test_unknown_type_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(type="video"))

    def test_gallery_card_rejected(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(card_type="gallery"))

    def test_explicit_summary_with_image(self):
        card = mcb.build_card(fields(card_type="summary"))
        self.assertEqual(card["twitter"]["twitter:card"], "summary")
        self.assertIn("twitter:image", card["twitter"])


class TestFieldContract(unittest.TestCase):
    def test_non_dict_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card([("title", "T")])

    def test_missing_required_field(self):
        for key in ("title", "description", "url", "site_name"):
            f = {k: v for k, v in fields().items() if k != key}
            with self.assertRaises(mcb.MetaCardError):
                mcb.build_card(f)

    def test_empty_title_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(title="   "))

    def test_non_str_title_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(title=42))

    def test_control_chars_rejected(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(description="has \x00 null"))

    def test_newline_in_title_rejected(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(title="two\nlines"))

    def test_surrounding_whitespace_stripped(self):
        card = mcb.build_card(fields(title="  Padded  "))
        self.assertEqual(card["og"]["og:title"], "Padded")

    def test_none_value_raises(self):
        # explicit None fails closed except on the optional keys that omit
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(title=None))

    def test_unknown_field_raises(self):
        with self.assertRaises(mcb.MetaCardError) as cm:
            mcb.build_card(fields(og_locale="en_US"))
        self.assertIn("og_locale", str(cm.exception))

    def test_input_not_mutated(self):
        f = fields()
        frozen = copy.deepcopy(f)
        mcb.build_card(f)
        self.assertEqual(f, frozen)


class TestAirGap(unittest.TestCase):
    def test_brand_in_title_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(title="Glass-Thorn case study"))

    def test_l2_word_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(
                description="moved from L" + "2 work"))

    def test_brand_in_url_raises(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.build_card(fields(url="https://e.com/glas" + "sthorn/x"))


class TestRender(unittest.TestCase):
    def test_render_property_vs_name(self):
        card = mcb.build_card(fields())
        out = mcb.render_meta_tags(card)
        self.assertIn('<meta property="og:title" content="Benchmark Suite v3 Released">', out)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', out)
        self.assertNotIn('property="twitter:', out)
        self.assertNotIn('name="og:', out)

    def test_render_escaped_attribute(self):
        card = mcb.build_card(fields(title='A "B" & C'))
        out = mcb.render_meta_tags(card)
        line = [ln for ln in out.splitlines() if "og:title" in ln][0]
        self.assertEqual(
            line, '<meta property="og:title" content="A &quot;B&quot; &amp; C">')

    def test_render_order_og_first(self):
        out = mcb.render_meta_tags(mcb.build_card(fields())).splitlines()
        self.assertTrue(all(ln.startswith('<meta property="og:') for ln in out[:len(mcb.build_card(fields())["og"])]))

    def test_render_line_count(self):
        card = mcb.build_card(fields(type="article", published="2027-01-01",
                                     twitter_site="e", twitter_creator="c"))
        out = mcb.render_meta_tags(card)
        self.assertEqual(len(out.splitlines()),
                         len(card["og"]) + len(card["twitter"]))

    def test_render_rejects_garbage(self):
        with self.assertRaises(mcb.MetaCardError):
            mcb.render_meta_tags({"og": {}})
        with self.assertRaises(mcb.MetaCardError):
            mcb.render_meta_tags("not a card")


class TestEndToEnd(unittest.TestCase):
    def test_full_article_card(self):
        f = fields(type="article", published="2027-01-01T00:00:00Z",
                   twitter_site="eval_dev", twitter_creator="author_a",
                   twitter_title="Short X title",
                   twitter_description="Shorter X description.")
        card = mcb.build_card(f)
        self.assertEqual(card["warnings"], [])
        self.assertEqual(card["og"]["article:published_time"], "2027-01-01T00:00:00Z")
        self.assertEqual(card["twitter"]["twitter:title"], "Short X title")
        self.assertEqual(card["og"]["og:image:alt"], "Bar chart of pass@k scores")
        self.assertEqual(card["twitter"]["twitter:image:alt"],
                         "Bar chart of pass@k scores")
        out = mcb.render_meta_tags(card)
        self.assertEqual(len(out.splitlines()),
                         len(card["og"]) + len(card["twitter"]))


if __name__ == "__main__":
    unittest.main()
