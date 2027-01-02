import pytest

from document_intelligence.answers import Draft, answer, linked, quantities
from document_intelligence.retrieval import Hit


class Candidate:
    def __init__(self, text: str) -> None:
        self.text = text

    def generate(self, question: str, context: list[Hit]) -> Draft:
        return Draft(status="supported", answer=self.text, sources=[1, 2])


@pytest.mark.parametrize(
    "candidate", ["3.50 °C", "-3.50", "-3.50 ms", "12 °C", "12", "12 MW", "12%"]
)
def test_reject_changed_units_or_sign(candidate: str) -> None:
    hits = [
        Hit(id="t", page=1, text="Minimum \u22123.50 °C, maximum 12 ms"),
        Hit(id="w", page=2, text="Limit 4 MW and 5%"),
    ]
    assert answer("minimum", hits, Candidate(candidate)).status == "insufficient"
    assert answer("minimum", hits, Candidate("-3.50 °C")).status == "supported"
    assert quantities("12,50 kWh and 10 m/s") == {("12,50", "kWh"), ("10", "m/s")}


def test_each_part_requires_actual_sources() -> None:
    hits = [
        Hit(id="a", page=1, text="Default mode is Eco.", complete_page_text=True),
        Hit(id="b", page=2, text="Mode Interval (ms)\nEco 40\nFast 12", complete_page_text=True),
    ]
    result = linked("default mode interval; Fast interval", hits)
    assert result.text == "Eco · 40 ms\nFast · 12 ms"
    assert result.citations == ["a", "b"]
    assert [c.citations for c in result.claims] == [["a", "b"], ["b"]]
    for question in ["unknown; Fast interval", "Fast interval;", "Fast interval", "a;b;c;d"]:
        assert linked(question, hits).status == "insufficient"
    assert linked("default mode interval; Fast interval", hits[1:]).status == "insufficient"
