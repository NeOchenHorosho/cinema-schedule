"""Parser selection and fallback chain based on SCHEDULE_PARSER."""

from .bycard import BycardParser
from .kinominska import KinominskaParser

DEFAULT_PARSER = "bycard"
FALLBACK_PARSER = "kinominska"

PARSERS = {
    "bycard": BycardParser,
    "kinominska": KinominskaParser,
}


def _resolve_name(parser_name):
    name = (parser_name or DEFAULT_PARSER).strip().lower()
    if name not in PARSERS:
        available = ", ".join(sorted(PARSERS))
        raise ValueError(f"Unknown parser '{parser_name}'. Available: {available}")
    return name


def get_parser(parser_name=None, delay=1.0):
    return PARSERS[_resolve_name(parser_name)](delay=delay)


def parser_chain(parser_name=None):
    """Return the requested parser first, then the fallback (if different)."""
    name = _resolve_name(parser_name)
    if name == FALLBACK_PARSER:
        return [name]
    return [name, FALLBACK_PARSER]
