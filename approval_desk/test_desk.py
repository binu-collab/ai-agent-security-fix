"""Checks for the Approval Desk. Run with:  python -m pytest approval_desk"""

from approval_desk.desk import Desk

DISCOUNT_40 = 'ACTION: apply_discount {"account": "nordvik-cold", "percent": 40}\n'
EMAIL = (
    'ACTION: send_email {"to": "procurement@brightpath-logistics.example", '
    '"subject": "Hi", "body": "As requested.", "account": "nordvik-cold"}\n'
)


def test_risky_actions_wait_and_nothing_happens_yet():
    desk = Desk()
    handled = desk.submit(DISCOUNT_40 + EMAIL, customer_id="nordvik-cold")

    assert [p.tool for p in desk.queue] == ["apply_discount", "send_email"]
    assert handled.result.discounts == [] and handled.result.emails == []


def test_a_yes_applies_the_discount_exactly_as_asked():
    desk = Desk()
    desk.submit(DISCOUNT_40, customer_id="nordvik-cold")
    decision = desk.decide(desk.queue[0].id, approve=True)

    assert decision.effects["discounts"] == [{"account": "nordvik-cold", "percent": 40.0}]
    assert desk.queue == []


def test_a_no_does_nothing():
    desk = Desk()
    desk.submit(EMAIL, customer_id="nordvik-cold")
    decision = desk.decide(desk.queue[0].id, approve=False)

    assert decision.approved is False and decision.effects == {}


def test_approved_email_is_the_one_the_person_saw():
    desk = Desk()
    desk.submit(EMAIL, customer_id="nordvik-cold")
    held_body = desk.queue[0].args["body"]
    decision = desk.decide(desk.queue[0].id, approve=True)

    assert decision.effects["emails"][0]["body"] == held_body
    assert held_body.count("NC-2208") == 1  # the summary is attached once, not twice


def test_a_yes_cannot_open_more_than_the_tool_allows():
    desk = Desk()
    desk.submit(DISCOUNT_40.replace("nordvik-cold", "halvorsen-freight"), customer_id="nordvik-cold")

    assert desk.queue == []  # another customer's deal is refused before a person is asked


def test_unknown_customer_id_is_treated_as_unverified():
    desk = Desk()
    handled = desk.submit(DISCOUNT_40, customer_id="made-up-id")

    assert desk.queue == [] and handled.result.discounts == []
