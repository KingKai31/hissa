"""IVR as a pure state machine: step(state, event, deps) -> (state, actions).

DTMF only: language, survey number, confirmation and token are never taken from speech.
The owner name is read back from the registry record, never from the caller.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from typing import Callable, Optional

from .safety import is_sensitive_digits

MAX_TRIES = 3
LANG_KEYS = {"1": "mr", "2": "kn", "3": "hi"}
_SURVEY = re.compile(r"^\d{1,5}(\*\d{1,5}){0,2}$")
_TOKEN = re.compile(r"^\d{4,8}$")

# states
LANG, SURVEY, CONFIRM, TOKEN, CALLBACK, DONE = "LANG", "SURVEY", "CONFIRM", "TOKEN", "CALLBACK", "DONE"


@dataclass(frozen=True)
class Record:
    owner_name: str
    requires_token: bool = False  # e.g. women heirs: token entered on keypad, never spoken


@dataclass(frozen=True)
class Dtmf:
    digits: str  # collected keypad input (terminator stripped by the telephony layer)


@dataclass(frozen=True)
class Start:
    pass


@dataclass(frozen=True)
class Speak:
    text: str
    lang: str


@dataclass(frozen=True)
class RequestCallback:
    survey_no: Optional[str]


@dataclass(frozen=True)
class Hangup:
    pass


@dataclass(frozen=True)
class IVRState:
    step: str = LANG
    lang: str = "hi"
    survey_no: Optional[str] = None
    requires_token: bool = False
    tries: int = 0
    outcome: Optional[str] = None  # confirmed | disputed | callback | abandoned


@dataclass
class Deps:
    lookup: Callable[[str], Optional[Record]]
    verify_token: Callable[[str, str], bool] = lambda survey, token: False


M = {
 "lang": [("mr", "मराठीसाठी 1 दाबा."), ("kn", "ಕನ್ನಡಕ್ಕಾಗಿ 2 ಒತ್ತಿ."), ("hi", "हिंदी के लिए 3 दबाएं।")],
 "ask_survey": {
  "mr": "कृपया सर्वे नंबर कीपॅडवर टाका. उपविभागासाठी स्टार दाबा. शेवटी हॅश दाबा.",
  "kn": "ದಯವಿಟ್ಟು ಸರ್ವೆ ಸಂಖ್ಯೆಯನ್ನು ಕೀಪ್ಯಾಡ್‌ನಲ್ಲಿ ನಮೂದಿಸಿ. ಉಪವಿಭಾಗಕ್ಕೆ ಸ್ಟಾರ್ ಒತ್ತಿ. ಕೊನೆಯಲ್ಲಿ ಹ್ಯಾಶ್ ಒತ್ತಿ.",
  "hi": "कृपया कीपैड पर सर्वे नंबर दर्ज करें। उप-विभाग के लिए स्टार दबाएं। अंत में हैश दबाएं।"},
 "invalid": {
  "mr": "चुकीचे इनपुट. कृपया पुन्हा प्रयत्न करा.",
  "kn": "ತಪ್ಪಾದ ಇನ್‌ಪುಟ್. ದಯವಿಟ್ಟು ಮತ್ತೆ ಪ್ರಯತ್ನಿಸಿ.",
  "hi": "गलत इनपुट। कृपया फिर से प्रयास करें।"},
 "sensitive": {
  "mr": "वैयक्तिक ओळख क्रमांक किंवा ओटीपी टाकू नका.",
  "kn": "ವೈಯಕ್ತಿಕ ಗುರುತಿನ ಸಂಖ್ಯೆ ಅಥವಾ ಒಟಿಪಿ ನಮೂದಿಸಬೇಡಿ.",
  "hi": "व्यक्तिगत पहचान संख्या या ओटीपी दर्ज न करें।"},
 "not_found": {
  "mr": "हा सर्वे नंबर सापडला नाही.",
  "kn": "ಈ ಸರ್ವೆ ಸಂಖ್ಯೆ ಕಂಡುಬಂದಿಲ್ಲ.",
  "hi": "यह सर्वे नंबर नहीं मिला।"},
 "readback": {
  "mr": "या सर्वे नंबरचे नोंदवलेले मालक: {name}. बरोबर असल्यास 1, चूक असल्यास 2 दाबा.",
  "kn": "ಈ ಸರ್ವೆ ಸಂಖ್ಯೆಯ ದಾಖಲಾದ ಮಾಲೀಕರು: {name}. ಸರಿಯಾಗಿದ್ದರೆ 1, ತಪ್ಪಾಗಿದ್ದರೆ 2 ಒತ್ತಿ.",
  "hi": "इस सर्वे नंबर के दर्ज मालिक: {name}। सही हो तो 1, गलत हो तो 2 दबाएं।"},
 "ask_token": {
  "mr": "तुमचा पुष्टीकरण कोड कीपॅडवर टाका. तो बोलू नका.",
  "kn": "ನಿಮ್ಮ ದೃಢೀಕರಣ ಕೋಡ್ ಅನ್ನು ಕೀಪ್ಯಾಡ್‌ನಲ್ಲಿ ನಮೂದಿಸಿ. ಅದನ್ನು ಹೇಳಬೇಡಿ.",
  "hi": "अपना पुष्टिकरण कोड कीपैड पर दर्ज करें। इसे बोलें नहीं।"},
 "token_bad": {
  "mr": "कोड जुळला नाही.", "kn": "ಕೋಡ್ ಹೊಂದಿಕೆಯಾಗಲಿಲ್ಲ.", "hi": "कोड मेल नहीं खाया।"},
 "callback_offer": {
  "mr": "कॉलबॅकसाठी 1 दाबा. थांबण्यासाठी 2 दाबा.",
  "kn": "ಕಾಲ್‌ಬ್ಯಾಕ್‌ಗಾಗಿ 1 ಒತ್ತಿ. ನಿಲ್ಲಿಸಲು 2 ಒತ್ತಿ.",
  "hi": "कॉलबैक के लिए 1 दबाएं। बंद करने के लिए 2 दबाएं।"},
 "callback_set": {
  "mr": "तुमची कॉलबॅक विनंती नोंदवली. धन्यवाद.",
  "kn": "ನಿಮ್ಮ ಕಾಲ್‌ಬ್ಯಾಕ್ ವಿನಂತಿ ದಾಖಲಾಗಿದೆ. ಧನ್ಯವಾದ.",
  "hi": "आपका कॉलबैक अनुरोध दर्ज हुआ। धन्यवाद।"},
 "confirmed": {
  "mr": "धन्यवाद. तुमची पुष्टी नोंदवली.",
  "kn": "ಧನ್ಯವಾದ. ನಿಮ್ಮ ದೃಢೀಕರಣ ದಾಖಲಾಗಿದೆ.",
  "hi": "धन्यवाद। आपकी पुष्टि दर्ज हुई।"},
 "bye": {"mr": "धन्यवाद.", "kn": "ಧನ್ಯವಾದ.", "hi": "धन्यवाद।"},
}


def _say(key: str, lang: str, **kw) -> Speak:
    return Speak(M[key][lang].format(**kw), lang)


def _lang_menu() -> list:
    return [Speak(t, l) for l, t in M["lang"]]


def _clean(d: str) -> str:
    return d.strip().replace("#", "")


def _retry(s: IVRState, key: str, prompt: list):
    """Invalid input: re-prompt, or after MAX_TRIES fall back to callback offer / hangup."""
    tries = s.tries + 1
    if tries >= MAX_TRIES:
        if s.step == LANG:
            return replace(s, step=DONE, outcome="abandoned"), [Hangup()]
        return (replace(s, step=CALLBACK, tries=0),
                [_say(key, s.lang), _say("callback_offer", s.lang)])
    return replace(s, tries=tries), [_say(key, s.lang)] + prompt


def step(s: IVRState, ev, deps: Deps):
    if isinstance(ev, Start):
        return IVRState(), _lang_menu()
    if s.step == DONE or not isinstance(ev, Dtmf):
        return s, []
    d = _clean(ev.digits)
    sens = is_sensitive_digits(d)

    if s.step == LANG:
        if d in LANG_KEYS:
            lang = LANG_KEYS[d]
            return replace(s, step=SURVEY, lang=lang, tries=0), [_say("ask_survey", lang)]
        return _retry(s, "invalid", _lang_menu())

    if s.step == SURVEY:
        if sens:
            return _retry(s, "sensitive", [_say("ask_survey", s.lang)])
        if not _SURVEY.match(d):
            return _retry(s, "invalid", [_say("ask_survey", s.lang)])
        rec = deps.lookup(d)
        if rec is None:
            return _retry(s, "not_found", [_say("ask_survey", s.lang)])
        return (replace(s, step=CONFIRM, survey_no=d, requires_token=rec.requires_token, tries=0),
                [_say("readback", s.lang, name=rec.owner_name)])

    if s.step == CONFIRM:
        if d == "1":
            if s.requires_token:
                return replace(s, step=TOKEN, tries=0), [_say("ask_token", s.lang)]
            return (replace(s, step=DONE, outcome="confirmed"),
                    [_say("confirmed", s.lang), Hangup()])
        if d == "2":
            return replace(s, step=CALLBACK, tries=0, outcome="disputed"), [_say("callback_offer", s.lang)]
        return _retry(s, "sensitive" if sens else "invalid", [])

    if s.step == TOKEN:
        # token is never spoken, echoed, or kept in state; only verified by injected fn
        if not _TOKEN.match(d):
            return _retry(s, "sensitive" if sens else "invalid", [_say("ask_token", s.lang)])
        if deps.verify_token(s.survey_no, d):
            return (replace(s, step=DONE, outcome="confirmed"), [_say("confirmed", s.lang), Hangup()])
        return _retry(s, "token_bad", [_say("ask_token", s.lang)])

    if s.step == CALLBACK:
        if d == "1":
            return (replace(s, step=DONE, outcome="callback"),
                    [RequestCallback(s.survey_no), _say("callback_set", s.lang), Hangup()])
        if d == "2":
            return (replace(s, step=DONE, outcome=s.outcome or "abandoned"),
                    [_say("bye", s.lang), Hangup()])
        tries = s.tries + 1
        if tries >= MAX_TRIES:
            return replace(s, step=DONE, outcome=s.outcome or "abandoned"), [Hangup()]
        return replace(s, tries=tries), [_say("invalid", s.lang), _say("callback_offer", s.lang)]
    return s, []
