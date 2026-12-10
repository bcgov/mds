import pytest
from app.common.types.permit_condition_model import PermitConditions
from app.pipelines.permit_condition_extraction.components.permit_condition_section_combiner import (
    PermitConditionSectionCombiner,
)
from haystack import Document


@pytest.fixture
def combiner():
    return PermitConditionSectionCombiner()


def test_permit_condition_section_combiner_run(combiner):
    documents = [
        Document(
            content='{"text": "A. This is a test.", "id": "1"}',
            meta={"bounding_box": {"left": 1, "bottom": 2, "right": 3, "top": 4}},
        ),
        Document(
            content='{"text": "1. This is a title.", "id": "2"}',
            meta={"bounding_box": {"left": 2, "bottom": 2, "right": 3, "top": 4}},
        ),
        Document(
            content='{"text": "This is another.", "id": "3"}',
            meta={"bounding_box": {"left": 1, "bottom": 5, "right": 4, "top": 3}},
            
        ),
        Document(
            content='{"text": "This is a combined section.", "id": "31"}',
            meta={"bounding_box": {"left": 1, "bottom": 5, "right": 4, "top": 3}},
            
        ),
        Document(
            content='{"text": "(a) This is yet another test.", "id": "4"}',
            meta={"bounding_box": {"left": 1, "bottom": 2, "right": 3, "top": 4}},
        ),
    ]

    result = combiner.run(documents)

    assert isinstance(result, dict)
    assert "conditions" in result
    assert isinstance(result["conditions"], PermitConditions)
    assert len(result["conditions"].conditions) == 3

    condition1 = result["conditions"].conditions[0]

    assert condition1.section == "A"
    assert condition1.section_title == ""
    assert condition1.paragraph is None
    assert condition1.subparagraph is None
    assert condition1.clause is None
    assert condition1.subclause is None
    assert condition1.subsubclause is None
    assert condition1.condition_title == None
    assert condition1.condition_text == "This is a test."
    assert condition1.page_number == 1
    assert condition1.id == "1"
    assert condition1.meta == {
        "bounding_box": {"left": 1, "bottom": 2, "right": 3, "top": 4}
    }

    condition2 = result["conditions"].conditions[1]
    assert condition2.section == "A"
    assert condition2.section_title == ""
    assert condition2.paragraph == "1"
    assert condition2.subparagraph == None
    assert condition2.clause is None
    assert condition2.subclause is None
    assert condition2.subsubclause is None
    assert condition2.condition_title == "This is a title."
    assert condition2.condition_text == "This is another.\nThis is a combined section."
    assert condition2.page_number == 1
    assert condition2.id == "3"
    assert condition2.meta == {
        "bounding_box": {"left": 1, "bottom": 5, "right": 4, "top": 3}
    }

    condition3 = result["conditions"].conditions[2]
    assert condition3.section == "A"
    assert condition3.section_title == ""
    assert condition3.paragraph == "1"
    assert condition3.subparagraph == "a"
    assert condition3.clause is None
    assert condition3.subclause is None
    assert condition3.subsubclause is None
    assert condition3.condition_title is None
    assert condition3.condition_text == "This is yet another test."
    assert condition3.page_number == 1
    assert condition3.id == "4"
    assert condition3.meta == {
        "bounding_box": {"left": 1, "bottom": 2, "right": 3, "top": 4}
    }


def _doc(doc_id, text, left, top):
    return Document(
        content=f'{{"text": "{text}", "id": "{doc_id}"}}',
        meta={"bounding_box": {"left": left, "top": top, "bottom": top + 0.2, "right": 7}},
    )


def test_permit_condition_section_combiner_repeated_section_letter_creates_separate_sections(combiner):
    """
    A permit can (incorrectly) use the same letter for two sections. The second section's conditions
    must not be merged into the first section's conditions that have the same section header.
    """
    documents = [
        _doc("1", "D. Reclamation and Closure Plan", 1.0, 1.0),
        _doc("2", "1. General", 1.0, 1.5),
        _doc("3", "(a) The Permittee must implement reclamation.", 1.4, 2.0),
        _doc("4", "D. SECURITY PAYMENTS", 1.0, 3.0),
        _doc("5", "1. Reclamation Security", 1.0, 3.5),
        _doc("6", "(a) The Permittee must deposit security.", 1.4, 4.0),
    ]

    conditions = combiner.run(documents)["conditions"].conditions
    numbered = [(c.section, c.paragraph, c.subparagraph, c.condition_text) for c in conditions]

    assert numbered == [
        ("D", None, None, "Reclamation and Closure Plan"),
        ("D", "1", None, "General"),
        ("D", "1", "a", "The Permittee must implement reclamation."),
        ("D", None, None, "SECURITY PAYMENTS"),
        ("D", "1", None, "Reclamation Security"),
        ("D", "1", "a", "The Permittee must deposit security."),
    ]
