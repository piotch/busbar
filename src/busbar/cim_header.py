"""Read the profile declarations from a CIM XML file's header.

A CIM XML file opens with an md:FullModel header that declares, in
md:Model.profile, the exact versioned profile IRI(s) the producer claims.
This reads that header only, so it stays fast on large files, and it does
not judge whether the payload actually conforms.
"""
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree.ElementTree import ParseError

from defusedxml.ElementTree import iterparse

RDF = "{http://www.w3.org/1999/02/22-rdf-syntax-ns#}"
MD = "{http://iec.ch/TC57/61970-552/ModelDescription/1#}"


def declared_profiles(source):
    """Return the sorted profile IRIs declared in the leading md:FullModel.

    `source` is a path or a binary file object. Raises ValueError when the
    file is not readable XML, does not open with md:FullModel, or declares
    no profile or a profile that is not an http(s) IRI.
    """
    stream = Path(source).open("rb") if isinstance(source, (str, Path)) else source
    try:
        events = iterparse(stream, events=("start", "end"))
        root = next(events, (None, None))[1]
        header = next(events, (None, None))[1]
        if root is None or root.tag != RDF + "RDF" or header is None or header.tag != MD + "FullModel":
            raise ValueError("The file does not open with a CIM FullModel header")
        for event, element in events:
            if event == "end" and element is header:
                profiles = {(node.get(RDF + "resource") or node.text or "").strip()
                            for node in element.findall(MD + "Model.profile")}
                if profiles and all(urlsplit(value).scheme in {"http", "https"} for value in profiles):
                    return sorted(profiles)
                raise ValueError("The FullModel header declares no valid profile IRI")
        raise ValueError("The CIM FullModel header is not closed")
    except ParseError as error:
        raise ValueError(f"Unreadable CIM XML header: {error}") from error
    finally:
        if stream is not source:
            stream.close()
