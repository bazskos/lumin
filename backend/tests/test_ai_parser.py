"""
Egységtesztek a nyelvi modell válaszát feldolgozó JSON-kivonó és validáló függvényekhez.
"""
import json

import pytest

from app.services.ai_generator import (
    _extract_first_json,
    _validate_completion,
    _validate_flashcards,
    _validate_quiz,
)


def test_extracts_json_from_markdown_code_fence():
    raw = '```json\n[{"front": "Fogalom", "back": "Magyarázat"}]\n```'

    assert json.loads(_extract_first_json(raw)) == [{"front": "Fogalom", "back": "Magyarázat"}]


def test_extracts_json_surrounded_by_extra_text():
    raw = 'Természetesen, itt a kvíz: [{"question": "Mi ez?"}] Remélem, segítettem!'

    assert _extract_first_json(raw) == '[{"question": "Mi ez?"}]'


def test_handles_nested_structures():
    raw = 'Válasz: {"a": [1, 2, {"b": [3]}], "c": {"d": 4}} vége'

    assert json.loads(_extract_first_json(raw)) == {"a": [1, 2, {"b": [3]}], "c": {"d": 4}}


def test_ignores_brackets_inside_string_values():
    raw = '{"question": "Mit jelent a } és a ] jel?", "note": "idézőjel: \\" }"} utószöveg'

    assert json.loads(_extract_first_json(raw)) == {
        "question": "Mit jelent a } és a ] jel?",
        "note": 'idézőjel: " }',
    }


def test_raises_when_response_contains_no_json():
    with pytest.raises(ValueError):
        _extract_first_json("Sajnos nem tudok válaszolni.")


def test_raises_when_json_is_not_closed():
    with pytest.raises(ValueError):
        _extract_first_json('[{"question": "Félbemaradt"')


def test_quiz_validation_accepts_valid_quiz():
    quiz = [{"question": "Kérdés?", "options": ["A", "B"], "correct_answer": "A"}]

    assert _validate_quiz(quiz) == quiz


@pytest.mark.parametrize(
    "invalid_quiz",
    [
        {"question": "Nem tömb"},
        [{"options": ["A", "B"], "correct_answer": "A"}],
        [{"question": "Kérdés?", "options": ["A"], "correct_answer": "A"}],
        [{"question": "Kérdés?", "options": ["A", "B"]}],
    ],
)
def test_quiz_validation_rejects_invalid_structure(invalid_quiz):
    with pytest.raises(ValueError):
        _validate_quiz(invalid_quiz)


def test_completion_validation_requires_all_parts():
    with pytest.raises(ValueError):
        _validate_completion([{"part_before": "A sejt", "hidden_part": "", "part_after": "termel."}])


def test_flashcard_validation_requires_front_and_back():
    with pytest.raises(ValueError):
        _validate_flashcards([{"front": "Fogalom"}])
