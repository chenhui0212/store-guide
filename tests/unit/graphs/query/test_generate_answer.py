from graphs.query.nodes import generate_answer as node


def test_answer_type_depends_on_item_matches_not_wording(monkeypatch):
    pending = {"mention": "笔记本", "confirmed": None, "options": ["笔记本 A", "笔记本 B"]}
    confirmed = {"mention": "笔记本 A", "confirmed": "笔记本 A", "options": []}
    result = node.generate_answer({"question": "笔记本如何保养？", "item_matches": [pending]})
    monkeypatch.setattr(node, "_answer_from_references", lambda state: result["answer"])

    assert result["answer_type"] == "item_clarification"
    assert node.generate_answer({"question": "笔记本 A 如何保养？", "item_matches": [confirmed]})["answer_type"] == "text"


def test_missing_product_takes_priority_over_candidates():
    pending = {"mention": "笔记本", "confirmed": None, "options": ["笔记本 A", "笔记本 B"]}
    missing = {"mention": "显示器", "confirmed": None, "options": []}

    result = node.generate_answer({"question": "笔记本和显示器如何保养？", "item_matches": [pending, missing]})

    assert result["answer_type"] == "text"
    assert "显示器" in result["answer"]
    assert "笔记本 A" not in result["answer"]
