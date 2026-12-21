"""Two proof-reading checks for the concordance, kept apart from the ODT/HTML plumbing.

Check 1 - the comma before a reference
    A phrase is followed by a comma and then its reference: ``according to his a., Mt. 25:15``.
    Two things go wrong when the concordance is edited by hand:

    * ``missing-comma``   - ``according to his a. Mt. 25:15``
    * ``comma-no-space``  - ``according to his a.,Mt. 25:15``

    A reference straight after ``?`` or ``!`` carries no comma anywhere in the concordance, so that is
    the house style and is not reported; neither is a reference straight after the headword.

Check 2 - LORD (small capitals, Jehovah) against Lord (ordinary type, Adonai)
    In the ODT the small capitals are an ``L`` followed by a small-capitals span ``ord``.  A phrase's
    ``Lord`` / ``LORD`` is compared with the form the KJV prints in the verses the phrase cites
    (``data/lord_forms.json``).
"""

import html
import json
import re
from dataclasses import dataclass

# Stands in for L + <small-capitals>ord</small-capitals> while the ODT text is processed as plain text.
LORD_SC_MARKER = "\x00LORD_SC\x00"

CONNECTORS = {"of", "the", "in", "at", "on", "to", "a", "and", "for", "by", "from", "with", "upon"}
_LORD_WORD = re.compile(re.escape(LORD_SC_MARKER) + r"|\bLORD\b|\bLord\b")
_PARENTHETICALS = re.compile(r"(?:\([^)]*\)\s*)+")
_PLACEHOLDER = "\x01{kind}{number}\x01"


@dataclass
class CommaProblem:
    """A reference that is not properly preceded by ", "."""

    kind: str  # "missing-comma" or "comma-no-space"
    insert_at: int  # where in the segment the red marker goes
    ref_text: str


@dataclass
class LordProblem:
    """A Lord / LORD in a phrase that the cited verses do not support."""

    start: int
    end: int
    shown: str  # "LORD" (small capitals) or "Lord" (ordinary)
    cited: list  # [(verse key, forms the KJV prints there)]


@dataclass
class CheckContext:
    """What the checks need to know about the paragraph being processed."""

    verses: dict  # KJV text by "Book c:v"
    lord_forms: dict  # which Lord form the KJV prints in each verse
    issues: list  # the page's issue list, appended to by the checks
    root_word: str  # the entry's headword


def load_lord_forms(path):
    """Load ``{"Genesis 15:2": ["Lord"], ...}``, or return an empty dict if the file is missing."""
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        return {}


# ------------------------------------------------------------
# Check 1
# ------------------------------------------------------------
def _is_headword_phrase(before, first_segment):
    """True for headword text that needs no comma, e.g. ``(-s)`` or ``of the Lord``."""
    if not (words := before.split()):
        return True
    if _PARENTHETICALS.fullmatch(before):
        return True
    if all(w.isupper() or w == LORD_SC_MARKER for w in words):
        return True
    return first_segment and words[0] in CONNECTORS and not re.search(r"[.,;|]", before)


def _comma_problem(seg, start, ref_text, first_segment, is_first_ref):
    """Return a CommaProblem for the reference at `start`, or None if it is fine."""
    before = seg[:start].rstrip()
    gap = seg[len(before) : start]
    if before.endswith(","):
        return CommaProblem("comma-no-space", start, ref_text) if not gap else None
    if not before or before[-1] in ";?!|:":
        return None
    if not is_first_ref or _is_headword_phrase(before, first_segment):
        return None
    return CommaProblem("missing-comma", len(before), ref_text)


def find_comma_problems(seg, ref_spans, first_segment):
    """Find references in `seg` that lack the comma (or the space after it).

    `ref_spans` is a list of (start, end) positions of the references in `seg`.
    """
    problems = []
    for number, (start, end) in enumerate(ref_spans):
        if problem := _comma_problem(seg, start, seg[start:end], first_segment, number == 0):
            problems.append(problem)
    return problems


# ------------------------------------------------------------
# Check 2
# ------------------------------------------------------------
def lord_words(text):
    """Return [(start, end, "LORD" | "Lord")] for every Lord word in `text`."""
    words = []
    for found in _LORD_WORD.finditer(text):
        word = found.group(0)
        shown = "Lord" if word == "Lord" else "LORD"
        words.append((found.start(), found.end(), shown))
    return words


def _forms_for_cited(cited_keys, lord_forms):
    """Return [(key, forms)] for the cited verses in which the KJV prints a Lord at all."""
    seen, cited = set(), []
    for key in cited_keys:
        forms = lord_forms.get(key)
        if forms and key not in seen:
            seen.add(key)
            cited.append((key, forms))
    return cited


def find_lord_problems(phrase, cited_keys, lord_forms):
    """Compare the Lord words of `phrase` with the verses it cites.

    A word is reported when none of the cited verses that contain a Lord at all prints that form.
    """
    if not (cited := _forms_for_cited(cited_keys, lord_forms)):
        return []
    supported = {form for _, forms in cited for form in forms}
    return [
        LordProblem(start, end, shown, cited)
        for start, end, shown in lord_words(phrase)
        if shown not in supported
    ]


# ------------------------------------------------------------
# HTML for the flags (the surrounding page lives in add_hyperlinks.py)
# ------------------------------------------------------------
def _word_html(shown):
    """The Lord word as the concordance shows it."""
    return 'L<span class="lord-sc">ord</span>' if shown == "LORD" else "Lord"


def comma_flag_html(issue_id, problem):
    """HTML marker shown at the place where the comma (or the space) is missing."""
    if problem.kind == "missing-comma":
        label, advice = "Missing comma", "Add a comma before this reference"
    else:
        label, advice = "Missing space", "Add a space after the comma, before this reference"
    return (
        f'<span class="ref-pair comma-pair" id="{issue_id}"><span class="comma-flag">▾</span>'
        f'<span class="tooltip"><span class="tip-label tip-comma">{label}</span>'
        f"{advice}: <strong>{html.escape(problem.ref_text)}</strong></span></span>"
    )


def lord_flag_html(issue_id, problem):
    """HTML for a Lord word that disagrees with the cited verses."""
    wanted = "Lord" if problem.shown == "LORD" else "LORD"
    lines = "".join(
        f"<span class='tip-verse-key'>{html.escape(key)}: {_word_html(forms[0])}"
        f"{' / ' + _word_html(forms[1]) if len(forms) > 1 else ''}</span>"
        for key, forms in problem.cited
    )
    return (
        f'<span class="ref-pair" id="{issue_id}"><span class="lord-flag">'
        f"{_word_html(problem.shown)}</span>"
        f'<span class="tooltip"><span class="tip-label tip-lord">Lord / LORD</span>'
        f"The concordance shows <strong>{_word_html(problem.shown)}</strong> here, but the KJV "
        f"prints <strong>{_word_html(wanted)}</strong> in the cited verse(s):{lines}</span></span>"
    )


def placeholder(kind, number):
    """A token that survives the reference/linkifying steps and is swapped for HTML at the end."""
    return _PLACEHOLDER.format(kind=kind, number=number)
