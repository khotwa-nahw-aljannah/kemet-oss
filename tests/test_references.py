"""مصادر مراجع: كتب من OpenLibrary ووثائق من أرشيف الإنترنت — بمصادرها."""

from __future__ import annotations

import pytest

from app import references, tool_executor

OPENLIBRARY_PAYLOAD = {
    "numFound": 2,
    "docs": [
        {"title": "تاريخ مصر الحديث", "author_name": ["أحمد عادل"],
         "first_publish_year": 1987, "key": "/works/OL1234W"},
        {"title": "The Constitution of Egypt", "author_name": ["Nabil Shawkat"],
         "first_publish_year": 2012, "key": "/works/OL5678W"},
    ],
}

ARCHIVE_PAYLOAD = {
    "response": {"numFound": 1, "docs": [
        {"identifier": "egypt-constitution-1971", "title": "دستور 1971",
         "creator": "وزارة العدل", "year": "1971"},
    ]},
}


class _Response:
    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


class _Client:
    def __init__(self, responses):
        self.responses = list(responses)
        self.urls: list[str] = []

    async def get(self, url, **kwargs):
        self.urls.append(url)
        return self.responses.pop(0)

    async def aclose(self):
        return None


def test_openlibrary_results_carry_title_author_year_and_a_real_link():
    rows = references.parse_openlibrary(OPENLIBRARY_PAYLOAD, limit=2)

    assert rows[0]["title"] == "تاريخ مصر الحديث"
    assert rows[0]["author"] == "أحمد عادل"
    assert rows[0]["year"] == "1987"
    assert rows[0]["url"] == "https://openlibrary.org/works/OL1234W"
    assert rows[0]["source"] == "OpenLibrary"


def test_archive_results_link_to_the_item_page():
    rows = references.parse_archive(ARCHIVE_PAYLOAD, limit=1)

    assert rows[0]["url"] == "https://archive.org/details/egypt-constitution-1971"
    assert rows[0]["source"] == "Internet Archive"


def test_the_limit_is_respected():
    assert len(references.parse_openlibrary(OPENLIBRARY_PAYLOAD, limit=1)) == 1


def test_a_broken_payload_gives_nothing_instead_of_inventing_a_book():
    assert references.parse_openlibrary({"docs": [{"key": "/works/x"}]}) == []
    assert references.parse_archive({"response": {"docs": [{}]}}) == []


async def test_books_are_found_and_said_with_their_source():
    client = _Client([_Response(200, OPENLIBRARY_PAYLOAD)])

    result = await references.search_references("تاريخ مصر", client=client)

    assert result["ok"] is True
    assert result["source"] == "OpenLibrary"
    assert "openlibrary.org/works/OL1234W" in result["text"]


async def test_when_openlibrary_is_down_the_archive_is_tried():
    client = _Client([_Response(503), _Response(200, ARCHIVE_PAYLOAD)])

    result = await references.search_references("دستور 1971", client=client)

    assert result["ok"] is True
    assert result["source"] == "Internet Archive"
    assert "archive.org/details" in result["text"]


async def test_nothing_found_says_so_in_one_line():
    empty = _Response(200, {"docs": []})
    empty_archive = _Response(200, {"response": {"docs": []}})
    client = _Client([empty, empty_archive])

    result = await references.search_references("موضوع مش موجود", client=client)

    assert result["ok"] is False
    assert "مالقيتش" in result["text"]


async def test_a_non_json_answer_is_not_treated_as_results():
    client = _Client([_Response(200, None, text="<html>"), _Response(200, ARCHIVE_PAYLOAD)])

    result = await references.search_references("دستور", client=client)

    assert result["source"] == "Internet Archive"


async def test_an_empty_question_is_refused():
    with pytest.raises(references.ReferenceFailure):
        await references.search_references("   ")


def test_the_tool_is_registered_as_read_only():
    catalogue = {item["name"]: item for item in tool_executor.catalogue()}

    assert catalogue["web.reference"]["read_only"] is True
