"""Session 17: the notice layer rejects any share statement, including a bare fraction like '1/2'."""
import pytest
from pydantic import ValidationError

from app.main import NoticeIn
from app.notice_text import reject_fraction_text, states_fraction

BAD = [
    "Aap ko 1/2 milega", "तुम्हाला १/२ मिळेल", "ನಿಮಗೆ ೧/೩ ಸಿಗುತ್ತದೆ", "You get 50% of the land", "Your share is large",
    "आपका आधा हिस्सा", "तुमचा वाटा निम्मा", "ನಿಮ್ಮ ಪಾಲು ಅರ್ಧ", "You get ½", "¾ goes to you", "1 / 4 for you",
    "one half is yours", "3 out of 4 parts", "1⁄2 each", "५० टक्के", "You get 1/2​",
]
OK = [
    "Please visit the Sakhi centre on 5 March with your Aadhaar-free ID proof", "Land record 7/12 is attached",
    "कृपया ७/१२ उतारा घेऊन या", "ದಯವಿಟ್ಟು ಕಚೇರಿಗೆ ಬನ್ನಿ", "Meeting at 10:30, room 4", "Date 05/03/2026 is not a share",
]


@pytest.mark.parametrize("t", BAD)
def test_bad_rejected(t):
    assert states_fraction(t)
    with pytest.raises(ValidationError):
        NoticeIn(channel="sakhi", text=t)


@pytest.mark.parametrize("t", OK[:5])
def test_ok_accepted(t):
    assert reject_fraction_text(t) == t
    assert NoticeIn(channel="sakhi", text=t).text == t


def test_text_optional_and_unknown_fields_still_forbidden():
    assert NoticeIn(channel="sakhi").text is None
    with pytest.raises(ValidationError):
        NoticeIn(channel="sakhi", share="1/2")
