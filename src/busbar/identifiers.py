"""Busbar identifiers, and the former ones still recorded in stored observations.

Observations in the bucket keep the IRIs they were made with. Read them through
current(), so a capture made under a former base counts as the same specification
and catalogue as one made today.
"""

ID = "https://busbar.example/id/"
# Former bases, newest first. When the base moves (to https://w3id.org/busbar/id/),
# the old ID joins this list.
FORMER = ("https://busbar.example/id/grid/",)


def current(iri):
    """The IRI as it is named today: a former base is replaced by ID; others are unchanged."""
    for base in FORMER:
        if iri.startswith(base):
            return ID + iri[len(base):]
    return iri


def path_of(iri):
    """The path under ID (uk/dno/enwl/catalogue) of a current or former Busbar IRI."""
    iri = current(iri)
    if not iri.startswith(ID):
        raise ValueError(f"Not a Busbar identifier: {iri}")
    return iri[len(ID):]
