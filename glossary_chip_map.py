"""Eval glossary chip mapper: technical terms -> plain-English tooltips.

Pure Python, stdlib only. Maps AI-eval terms (built-in defaults plus
caller-supplied glossaries) to concise, single-line, HTML-free
definitions, renders accessible ``<button class="glossary-chip">``
tooltips, and annotates prose by wrapping the first occurrence of each
known term. Strict L3 air-gap on terms and definitions.
"""
import html
import re

SCHEMA = "l3-portfolio/glossary-chip/v1"
MAX_DEFINITION_CHARS = 240
DEFAULT_GLOSSARY = {
    "hallucination": "The model states something confidently that is not true or not in the source material.",
    "pass@k": "The chance that at least one of k sampled attempts is correct.",
    "BLEU": "An automatic score comparing generated text with reference texts by matching word sequences.",
    "ROUGE": "An automatic score comparing generated text with references by counting overlapping words or phrases.",
    "perplexity": "How surprised a model is by text; lower means it predicts the text better.",
    "confidence interval": "A range showing the plausible values for a result, given sampling uncertainty.",
    "ground truth": "The accepted correct answer or label used to judge a model's output.",
    "benchmark": "A fixed set of tasks and scoring rules used to compare models fairly.",
    "LLM-as-judge": "Using a large language model to score or rank other models' outputs.",
    "RAG": "Retrieval-augmented generation: the model looks up relevant documents before answering.",
    "fine-tuning": "Training a pre-trained model further on a smaller, task-specific dataset.",
    "calibration": "How well a model's stated confidence matches how often it is actually right.",
    "evaluation harness": "The code that runs a model on test cases and records its scores.",
    "prompt injection": "Extra text in the input that changes what the model was asked to do.",
    "latency": "How long a request takes to return an answer.",
    "token": "A chunk of text, roughly a word or part of a word, that a model reads or writes.",
    "bias": "A systematic tendency for a model to favour some groups, topics, or answers over others.",
    "adversarial example": "An input slightly changed on purpose to make a model give a wrong answer.",
    "regression test": "A saved test that checks a fix still works after later changes.",
    "retrieval": "Finding the most relevant documents or passages for a query.",
}
_ALIASES = {
    "pass at k": "pass@k", "pass-at-k": "pass@k", "pass_at_k": "pass@k",
    "llm as judge": "LLM-as-judge", "llm_as_judge": "LLM-as-judge",
    "retrieval augmented generation": "RAG", "rag": "RAG",
    "fine tuning": "fine-tuning", "finetuning": "fine-tuning",
    "prompt_injection": "prompt injection", "adversarial_example": "adversarial example",
    "confidence_interval": "confidence interval", "ground_truth": "ground truth",
    "evaluation_harness": "evaluation harness", "regression_test": "regression test",
}


class GlossaryError(ValueError):
    pass


def _air_gap(text, field):
    if re.search(r"\bL2\b|GlassThorn", text, re.I):
        raise GlossaryError(f"{field} breaks the strict L3 air-gap")


def validate_definition(definition):
    """Return a stripped definition, enforcing concise plain-English form."""
    if not isinstance(definition, str) or not definition.strip():
        raise GlossaryError("definition must be a non-empty string")
    text = definition.strip()
    if "\n" in text or "\r" in text:
        raise GlossaryError("definition must be a single line")
    if len(text) > MAX_DEFINITION_CHARS:
        raise GlossaryError(f"definition must be <= {MAX_DEFINITION_CHARS} characters")
    if re.search(r"<[^>]+>", text):
        raise GlossaryError("definition must be plain text (no HTML tags)")
    _air_gap(text, "definition")
    return text


def _canonical_term(term):
    if not isinstance(term, str) or not term.strip():
        raise GlossaryError("term must be a non-empty string")
    cleaned = re.sub(r"\s+", " ", term.strip())
    return _ALIASES.get(cleaned.lower(), cleaned)


def build_glossary_map(entries):
    """Normalize a dict or ``[{term, definition}]`` list into a term map.

    Keys are canonical display terms; duplicate casefolds are rejected.
    """
    if isinstance(entries, dict):
        pairs = list(entries.items())
    elif isinstance(entries, (list, tuple)):
        pairs = []
        for entry in entries:
            if not isinstance(entry, dict) or "term" not in entry or "definition" not in entry:
                raise GlossaryError("each glossary entry needs term and definition")
            pairs.append((entry["term"], entry["definition"]))
    else:
        raise GlossaryError("glossary must be a dict or list of {term, definition}")
    result, seen = {}, set()
    for raw_term, definition in pairs:
        term = _canonical_term(raw_term)
        _air_gap(term, "term")
        if term.casefold() in seen:
            raise GlossaryError(f"duplicate glossary term: {term!r}")
        seen.add(term.casefold())
        result[term] = validate_definition(definition)
    return result


def _resolve_glossary(glossary):
    return build_glossary_map(glossary) if glossary is not None else dict(DEFAULT_GLOSSARY)


def lookup(term, *, glossary=None):
    """Return ``{term, definition, key}`` for a known term, else None."""
    if not isinstance(term, str) or not term.strip():
        return None
    canonical = _canonical_term(term)
    mapping = _resolve_glossary(glossary)
    for display, definition in mapping.items():
        if display.casefold() == canonical.casefold():
            return {"term": display, "definition": definition, "key": display.casefold()}
    return None


def build_chip(term, *, glossary=None):
    """Return a chip record for a known term, else None."""
    found = lookup(term, glossary=glossary)
    if found is None:
        return None
    return {**found, "aria_label": f"{found['term']}: {found['definition']}"}


def render_chip(term, *, glossary=None):
    """Accessible tooltip ``<button>`` for a known term; plain text if unknown."""
    chip = build_chip(term, glossary=glossary)
    if chip is None:
        return html.escape(term) if isinstance(term, str) else ""
    esc = lambda value: html.escape(value, quote=True)
    return (f'<button type="button" class="glossary-chip" data-term="{esc(chip["term"])}" '
            f'data-definition="{esc(chip["definition"])}" '
            f'aria-label="{esc(chip["aria_label"])}">{esc(chip["term"])}</button>')


def annotate_text(text, *, glossary=None, max_chips=None):
    """Escape prose, wrapping the first occurrence of each known term as a chip.

    Matching is case-insensitive with word boundaries, longest term first.
    ``max_chips`` caps how many distinct terms get chips (default: all).
    """
    if not isinstance(text, str):
        raise GlossaryError("text must be a string")
    if max_chips is not None and (isinstance(max_chips, bool)
                                  or not isinstance(max_chips, int) or max_chips < 0):
        raise GlossaryError("max_chips must be a non-negative integer")
    mapping = _resolve_glossary(glossary)
    if not mapping or not text:
        return html.escape(text)
    patterns = sorted(mapping, key=len, reverse=True)
    regex = re.compile(
        r"(?<![A-Za-z0-9])(" + "|".join(re.escape(p) for p in patterns) + r")(?![A-Za-z0-9])",
        re.IGNORECASE)
    used, chips = set(), 0
    parts, cursor = [], 0
    for match in regex.finditer(text):
        found = lookup(match.group(1), glossary=mapping)
        if found is None or found["key"] in used:
            continue
        if max_chips is not None and chips >= max_chips:
            continue
        parts.append(html.escape(text[cursor:match.start()]))
        parts.append(render_chip(found["term"], glossary=mapping))
        used.add(found["key"])
        chips += 1
        cursor = match.end()
    parts.append(html.escape(text[cursor:]))
    return "".join(parts)
