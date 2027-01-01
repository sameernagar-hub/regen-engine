"""Pay-to-apply flag: anti-scam notices pass, real requests for money are still caught (01-01)."""
import pytest

from engine.discovery.trust import jd_flags

FLAG = "pay to apply"


@pytest.mark.parametrize("text", [
    "Acme and its authorized recruitment agencies will never charge a candidate a registration fee, hiring fee, or any other fee.",
    "Scammers may induce you to pay a fee for services related to recruitment or training. Acme does NOT charge any "
    "application, processing, or training fee at any stage of the hiring process.",
    "We don\u2019t ask candidates for an application fee.",
    "There is no application fee.",
    "You will never be asked to pay for training.",
    "Discounted Employee Lease Car program, covering insurance, maintenance, and registration fees.",
])
def test_notices_are_not_flagged(text):
    assert FLAG not in jd_flags(text)


@pytest.mark.parametrize("text", [
    "A $50 application fee is required to proceed.",
    "Candidates pay for training before the start date.",
    "We do not charge for interviews, but a registration fee of $30 applies.",
    "We never charge an application fee. A refundable training fee is due before day one.",
    "There is no application fee. You must pay a fee for your background check.",
    "We do not require experience, you cover the onboarding fee.",
    "We do not ask for experience, pay for your equipment up front.",
    "The training fee is reimbursed after 90 days.",
    "We will not charge you until after the training fee is approved.",
])
def test_real_requests_are_still_flagged(text):
    assert FLAG in jd_flags(text)
