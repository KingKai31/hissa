import pytest
from hissa_voice.ivr import (CALLBACK, DONE, SURVEY, TOKEN, Deps, Dtmf, Hangup, IVRState,
                             Record, RequestCallback, Speak, Start, step)
from hissa_voice.safety import CallbackRegistry, OutboundNotAllowed, is_sensitive_digits
from hissa_voice.providers.mock import MockIVR

DB = {"123": Record("रामचंद्र पाटील"), "45*2": Record("सुनीता देशमुख", requires_token=True)}
TOKEN_VAL = "7391"
deps = Deps(lookup=DB.get, verify_token=lambda s, t: (s, t) == ("45*2", TOKEN_VAL))


def run(*inputs):
    s, acts = step(IVRState(), Start(), deps)
    allacts = list(acts)
    for i in inputs:
        s, a = step(s, Dtmf(i), deps)
        allacts += a
    return s, allacts


def texts(acts):
    return [a.text for a in acts if isinstance(a, Speak)]


def test_happy_path_readback_and_confirm():
    s, a = run("1", "123#", "1")
    assert s.outcome == "confirmed" and s.lang == "mr"
    assert any("रामचंद्र पाटील" in t for t in texts(a))
    assert isinstance(a[-1], Hangup)


@pytest.mark.parametrize("k,l", [("1", "mr"), ("2", "kn"), ("3", "hi")])
def test_language_pick(k, l):
    s, _ = run(k)
    assert s.step == SURVEY and s.lang == l


def test_dispute_then_callback():
    s, a = run("3", "123", "2", "1")
    assert s.outcome == "callback" and RequestCallback("123") in a


def test_dispute_then_decline():
    s, a = run("3", "123", "2", "2")
    assert s.outcome == "disputed" and s.step == DONE


def test_not_found_exhausts_to_callback_offer():
    s, a = run("3", "999", "998", "997")
    assert s.step == CALLBACK
    s, a = step(s, Dtmf("1"), deps)
    assert s.outcome == "callback" and RequestCallback(None) in a


def test_free_text_never_accepted():
    s, _ = run("1", "ramchandra", "abc")
    assert s.step == SURVEY and s.tries == 2 and s.survey_no is None


def test_language_exhaust_hangs_up():
    s, a = run("9", "9", "9")
    assert s.step == DONE and isinstance(a[-1], Hangup)


@pytest.mark.parametrize("digits", ["123456789012", "1234 5678 9012", "1234-5678-9012",
                                    "482910", "12345678", "1234567890123456"])
def test_aadhaar_otp_shapes_rejected(digits):
    assert is_sensitive_digits(digits)
    s, a = run("3", digits)
    assert s.survey_no is None and s.step == SURVEY
    assert any("ओटीपी" in t for t in texts(a))


def test_aadhaar_never_echoed_or_stored():
    s, a = run("3", "123456789012")
    assert "123456789012" not in repr(s) + repr(a)


def test_survey_numbers_not_flagged():
    for d in ["123", "45*2", "12345", "1*2*3"]:
        assert not is_sensitive_digits(d)


def test_women_heir_token_entered_never_spoken():
    s, a = run("3", "45*2", "1")
    assert s.step == TOKEN
    s, a2 = step(s, Dtmf(TOKEN_VAL), deps)
    assert s.outcome == "confirmed"
    assert TOKEN_VAL not in " ".join(texts(a + a2))
    assert TOKEN_VAL not in repr(s) + repr(a + a2)


def test_wrong_token_never_confirms():
    s, _ = run("3", "45*2", "1", "0000", "1111", "2222")
    assert s.outcome != "confirmed" and s.step == CALLBACK


def test_aadhaar_shaped_token_rejected():
    s, _ = run("3", "45*2", "1", "123456789012")
    assert s.step == TOKEN and s.outcome is None


def test_no_cold_outbound():
    reg, ivr = CallbackRegistry(), MockIVR()
    with pytest.raises(OutboundNotAllowed):
        reg.place("cb1", ivr)
    reg.request("cb1", "+910000000000")
    reg.place("cb1", ivr)
    assert ivr.callbacks == [("cb1", "+910000000000")]
    with pytest.raises(OutboundNotAllowed):
        reg.place("cb1", ivr)
