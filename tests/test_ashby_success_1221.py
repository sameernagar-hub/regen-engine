"""12-21: Ashby's "Success" heading counts as sent whatever the employer wrote under it; nothing else new does."""
import pytest

from engine.apply import runner


class Page:
    def __init__(self, body):
        self.body = body

    def click(self, *a, **k):
        pass

    def query_selector_all(self, sel):
        return []

    def inner_text(self, sel):
        return self.body


def result(body):
    gen = runner.submit_ashby(Page(body))
    try:
        while True:
            next(gen)
    except StopIteration as stop:
        return stop.value


HEAD = "Software Engineer\nLocation\nRemote\nOverview\nApplication\n"


@pytest.mark.parametrize("text", ["Lucky us! We have your application.", "Your application has been submitted!",
                                  "Thanks for applying to Example!"])
def test_custom_success_text_is_sent(text):
    assert result(HEAD + "Success\n" + text) == (True, "success")
    assert result((HEAD + "Success\n" + text).replace("\n", " ")) == (True, "success")


def test_known_wording_still_sent():
    assert result(HEAD + "Your application was successfully submitted.")[0] is True


@pytest.mark.parametrize("text", ["Name\nEmail\nSubmit Application", "",
                                  "Name\nYou will own customer success and application success metrics\nSubmit Application"])
def test_form_still_open_is_not_sent(text):
    assert result(HEAD + text) == (False, "no confirmation seen (captcha?)")


def test_errors_are_not_sent():
    assert result(HEAD + "Missing entry for required field: Email") == (False, "Missing entry for required field: Email")
    ok, why = result(HEAD + "Your application was flagged as possible spam")
    assert not ok and why.startswith("BOT-CHECK")
