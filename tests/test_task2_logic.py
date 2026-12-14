"""Test logic Task 2, chay tren CLI laptop: python -m pytest tests/ -q
Hoac khong co pytest: python tests/test_task2_logic.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from eval_golden import EMPTY, HIDDEN, UNKNOWN, is_correct, norm_label
from extract_state import VALID_COSTS, Extractor, load_champions, normalize_name

CHAMPIONS = Path(__file__).resolve().parent.parent / "configs" / "champions_set19.txt"


def test_champions_set19_counts():
    champions = load_champions(str(CHAMPIONS))
    assert len(champions) == 93  # 94 tuong, Akali x2 cung ten hien thi
    by_cost = {}
    for _, cost in champions:
        by_cost[cost] = by_cost.get(cost, 0) + 1
    assert by_cost == {1: 15, 2: 18, 3: 16, 4: 22, 5: 18, 7: 4}


def test_cost_7_valid_cost_6_invalid():
    assert 7 in VALID_COSTS
    assert 6 not in VALID_COSTS


def test_match_name_uses_cost_and_normalizes():
    ex = Extractor(rois={}, champions=load_champions(str(CHAMPIONS)))
    assert ex.match_name("Sona", cost=7) == "Sona"
    assert ex.match_name("KSante", cost=3) == "K'Sante"
    assert ex.match_name("Renata Glasc", cost=2) == "Renata Glasc"
    assert normalize_name("Nunu & Willump") == "nunuwillump"


def test_label_semantics():
    assert norm_label("") == UNKNOWN
    assert norm_label("UNKNOWN") == UNKNOWN
    assert norm_label("EMPTY") == EMPTY
    assert norm_label("HIDDEN") == HIDDEN
    assert is_correct(EMPTY, None)
    assert is_correct(HIDDEN, None)
    assert not is_correct(EMPTY, "Zoe")
    assert is_correct("76", "76")


if __name__ == "__main__":
    test_champions_set19_counts()
    test_cost_7_valid_cost_6_invalid()
    test_match_name_uses_cost_and_normalizes()
    test_label_semantics()
    print("test_task2_logic: 4/4 PASS")
