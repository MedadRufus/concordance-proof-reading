"""Unit tests for the comma and Lord / LORD proof-reading checks."""

import io

from odf.opendocument import OpenDocumentText, load
from odf.style import Style, TextProperties
from odf.text import P, Span

from add_hyperlinks import (  # pylint: disable=import-private-name
    _extract_text_with_lord,
    flag_segment,
    ref_pattern,
    restore_flags,
    small_caps_style_names,
)
from proofreading_checks import (
    LORD_SC_MARKER,
    CheckContext,
    find_comma_problems,
    find_lord_problems,
    load_lord_forms,
    lord_words,
)


def comma_kinds(seg, first_segment=False):
    """Kinds of comma problem found in `seg`."""
    spans = [(m.start(), m.end()) for m in ref_pattern.finditer(seg)]
    return [p.kind for p in find_comma_problems(seg, spans, first_segment)]


def test_reference_after_full_stop_without_comma_is_reported():
    """Reference after full stop without comma is reported."""
    assert comma_kinds("according to his a. Mt. 25:15; Acts 11:29") == ["missing-comma"]


def test_reference_after_a_word_without_comma_is_reported():
    """Reference after a word without comma is reported."""
    assert comma_kinds("to a. the truth 2 Tim. 2:25; Tit. 1:1") == ["missing-comma"]


def test_comma_then_reference_is_fine():
    """Comma then reference is fine."""
    assert not comma_kinds("according to his a., Mt. 25:15")


def test_comma_without_space_is_reported():
    """Comma without space is reported."""
    assert comma_kinds("keep under my b. and,1 Cor. 9:27") == ["comma-no-space"]


def test_comma_with_thin_space_is_fine():
    """Comma with thin space is fine."""
    assert not comma_kinds("know how to be a.,\u2006Phil. 4:12")


def test_reference_after_question_mark_is_house_style():
    """Reference after question mark is house style."""
    assert not comma_kinds("who can a. it? Joel 2:11")


def test_semicolon_between_references_is_fine():
    """Semicolon between references is fine."""
    assert not comma_kinds("exalt himself shall be a., Mt. 23:12; Lk. 14:11, 18:14")


def test_reference_straight_after_the_headword_is_fine():
    """Reference straight after the headword is fine."""
    assert not comma_kinds("Ps. 45:8; Pr. 7:17")


def test_headword_parentheticals_are_fine():
    """Headword parentheticals are fine."""
    assert not comma_kinds("(-s) (reward) Ps. 28:4; Eze. 7:27", first_segment=True)


def test_headword_phrase_is_fine_in_the_first_segment_only():
    """Headword phrase is fine in the first segment only."""
    assert not comma_kinds("of the Lord Is. 2:12, 13:6", first_segment=True)
    assert comma_kinds("of the Lord Is. 2:12, 13:6", first_segment=False) == ["missing-comma"]


def test_lord_words_tells_the_forms_apart():
    """Lord words tells the forms apart."""
    phrase = f"the {LORD_SC_MARKER} said unto my Lord"
    assert [shown for _, _, shown in lord_words(phrase)] == ["LORD", "Lord"]


FORMS = {"Revelation 4:8": ["Lord"], "Psalms 1:6": ["LORD"], "Psalms 110:1": ["LORD", "Lord"]}


def test_small_caps_lord_where_the_verse_has_ordinary_lord_is_reported():
    """Small caps lord where the verse has ordinary lord is reported."""
    problems = find_lord_problems(f"{LORD_SC_MARKER} God A., ", ["Revelation 4:8"], FORMS)
    assert [(p.shown, p.cited) for p in problems] == [("LORD", [("Revelation 4:8", ["Lord"])])]


def test_ordinary_lord_where_the_verse_has_small_caps_is_reported():
    """Ordinary lord where the verse has small caps is reported."""
    problems = find_lord_problems("Lord knoweth the way, ", ["Psalms 1:6"], FORMS)
    assert [p.shown for p in problems] == ["Lord"]


def test_matching_forms_are_fine():
    """Matching forms are fine."""
    assert not find_lord_problems("Lord God A., ", ["Revelation 4:8"], FORMS)
    assert not find_lord_problems(f"{LORD_SC_MARKER} knoweth, ", ["Psalms 1:6"], FORMS)


def test_a_verse_with_both_forms_supports_either():
    """A verse with both forms supports either."""
    assert not find_lord_problems("Lord said to my Lord, ", ["Psalms 110:1"], FORMS)


def test_cited_verses_without_a_lord_are_ignored():
    """Cited verses without a lord are ignored."""
    assert not find_lord_problems("Lord A., ", ["Genesis 1:1"], FORMS)
    assert not find_lord_problems("Lord A., ", [], FORMS)


def test_one_supporting_verse_among_several_is_enough():
    """One supporting verse among several is enough."""
    cited = ["Revelation 4:8", "Psalms 1:6"]
    assert not find_lord_problems(f"{LORD_SC_MARKER} A., ", cited, FORMS)


def test_flag_segment_marks_and_restores_both_problems():
    """Flag segment marks and restores both problems."""
    seg = f"{LORD_SC_MARKER} God A. Rev. 4:8"
    marked, flags = flag_segment(seg, CheckContext({}, FORMS, [], "ALMIGHTY"), False)
    assert len(flags) == 2
    assert "Rev. 4:8" in marked and "Lord" not in marked
    html_out = restore_flags(marked, flags)
    assert "comma-flag" in html_out and "lord-flag" in html_out


def test_flag_segment_leaves_a_clean_segment_alone():
    """Flag segment leaves a clean segment alone."""
    seg = "Lord God A., Rev. 4:8"
    assert flag_segment(seg, CheckContext({}, FORMS, [], "ALMIGHTY"), False) == (seg, {})


def test_flag_segment_records_issues_with_the_headword():
    """Flag segment records issues with the headword."""
    issues = []
    flag_segment("to his a. Mt. 25:15", CheckContext({}, FORMS, issues, "ABILITY"), False)
    assert [(i["type"], i["root"]) for i in issues] == [("missing-comma", "ABILITY")]


def _doc_with_small_caps_style(name):
    doc = OpenDocumentText()
    style = Style(name=name, family="text")
    style.addElement(TextProperties(fontvariant="small-caps"))
    doc.automaticstyles.addElement(style)
    plain = Style(name="T2", family="text")
    plain.addElement(TextProperties(fontweight="bold"))
    doc.automaticstyles.addElement(plain)
    para = P()
    para.addText("the L")
    span = Span(stylename=name)
    span.addText("ord")
    para.addElement(span)
    para.addText(" and the L")
    bold = Span(stylename="T2")
    bold.addText("ord")
    para.addElement(bold)
    doc.text.addElement(para)
    buffer = io.BytesIO()
    doc.write(buffer)
    buffer.seek(0)
    return load(buffer)


def test_small_caps_styles_are_found_by_their_formatting():
    """Small caps styles are found by their formatting."""
    doc = _doc_with_small_caps_style("T1685")
    assert "T1685" in small_caps_style_names(doc)
    assert "T2" not in small_caps_style_names(doc)


def test_small_caps_lord_becomes_the_marker_whatever_the_style_is_called():
    """Small caps lord becomes the marker whatever the style is called."""
    doc = _doc_with_small_caps_style("T1685")
    para = doc.getElementsByType(P)[0]
    text = _extract_text_with_lord(para, small_caps_style_names(doc))
    assert text == f"the {LORD_SC_MARKER} and the Lord"


def test_missing_forms_file_gives_an_empty_lookup(tmp_path):
    """Missing forms file gives an empty lookup."""
    assert not load_lord_forms(str(tmp_path / "nope.json"))
