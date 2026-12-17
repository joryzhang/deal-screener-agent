import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
from datetime import date
from screener import Deal, Profile, screen, screen_all

P = Profile(region="CN", student=True, student_region="ES", willing_card=True)
TODAY = date(2026, 12, 14)

def test_in_person_blocked():
    v = screen(Deal("OpenAI $100", in_person_city="San Francisco"), P, TODAY)
    assert v.status == "blocked" and "in-person" in v.reason

def test_expired_blocked():
    v = screen(Deal("Old deal", deadline="2026-10-31"), P, TODAY)
    assert v.status == "blocked" and "expired" in v.reason

def test_student_region_blocked():
    v = screen(Deal("US student", requires_student=True, student_regions=["US"]), P, TODAY)
    assert v.status == "blocked"

def test_card_unwilling_verify():
    p = Profile(region="CN", willing_card=False)
    v = screen(Deal("Card deal", requires_card=True), p, TODAY)
    assert v.status == "verify"

def test_claimable_and_sorting():
    deals = [Deal("B", deadline="2026-12-20"), Deal("A", deadline="2026-12-16"),
             Deal("X", in_person_city="London")]
    vs = screen_all(deals, P, TODAY)
    assert [v.deal for v in vs] == ["A", "B", "X"]


def test_maybe_and_region_data():
    p = Profile(region="CN", student=True, willing_card=True)
    v = screen(Deal(name="x", regions=["CN"], uncertain=True), p)
    assert v.status == "maybe"
    v = screen(Deal(name="y"), p)  # no region data
    assert v.status == "maybe"
    v = screen(Deal(name="z", regions=["US"]), p)
    assert v.status == "blocked"
