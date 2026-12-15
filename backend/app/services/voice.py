"""UC-18 (proposed) AI voice avatar.

Listen → Understand → Act → Show → Reply. Speech-to-text runs on-prem (optional open-source Whisper via
faster-whisper) or in the browser; this module does language detection (Marathi / Hindi / English), intent
and place extraction against the zone gazetteer (P-01 / D-08), runs the same twin services the operator UI
uses, returns map actions (fly, layer, panel) and a reply in the user's language with the data time and the
SIM label. Read and analyse only: state-changing requests (assign task, gate hold) are returned as drafts
that need operator confirmation. If place or intent is unclear it asks back instead of guessing.
No identity or face queries. No external AI API.
"""
import re

from .. import db
from ..geo import to_ll
from . import routing, capacity

DEV = re.compile(r"[ऀ-ॿ]")
MR_MARK = ["दाखवा", "आहेत", "कोणते", "घाटाचा", "मध्ये", "सध्या", "जवळ", "करा", "किती", "उद्या", "आणि", "रुग्णवाहिका", "चा ", "ची ", "चे "]
HI_MARK = ["दिखाओ", "दिखाइए", " है", "हैं", "करो", "कौन", "में", "सबसे", "नज़दीक", "नजदीक", "कितनी", "कल", "और", "का ", "की ", "के "]

GAZETTEER = {
    "Z-RK": ["ramkund", "ram kund", "रामकुंड", "राम कुंड"], "Z-LK": ["laxman kund", "lakshman kund", "लक्ष्मण कुंड", "लक्ष्मणकुंड"],
    "Z-GT": ["gandhi talav", "गांधी तलाव", "गांधी तालाब"], "Z-KP": ["kapaleshwar", "कपालेश्वर"],
    "Z-KG": ["kalsan", "कालसन", "काळसन"], "Z-NS": ["naroshankar", "नारोशंकर"], "Z-GP": ["gauri patangan", "गौरी पटांगण", "गौरी पटांगन"],
    "Z-RE": ["entry plaza", "ramkund entry", "प्रवेश"], "Z-KM": ["kalaram", "काळाराम", "कालाराम"], "Z-PV": ["panchavati", "पंचवटी"],
    "Z-TP": ["tapovan", "तपोवन"], "Z-SB": ["south bank", "दक्षिण किनारा"], "Z-TT": ["trimbakeshwar", "trimbak", "त्र्यंबकेश्वर", "त्रयंबकेश्वर", "त्र्यंबक"],
    "Z-TQ": ["darshan queue", "queue", "दर्शन रांग", "दर्शन कतार", "रांग"], "Z-KK": ["kushavarta", "कुशावर्त"],
}
NAMES = {"en": {}, "hi": {"Z-RK": "रामकुंड घाट", "Z-LK": "लक्ष्मण कुंड", "Z-NS": "नारोशंकर घाट", "Z-TT": "त्र्यंबकेश्वर मंदिर", "Z-KK": "कुशावर्त कुंड",
                          "Z-GT": "गांधी तालाब घाट", "Z-KG": "कालसन घाट", "Z-PV": "पंचवटी", "Z-TP": "तपोवन", "Z-KM": "कालाराम मंदिर मार्ग"},
         "mr": {"Z-RK": "रामकुंड घाट", "Z-LK": "लक्ष्मण कुंड", "Z-NS": "नारोशंकर घाट", "Z-TT": "त्र्यंबकेश्वर मंदिर", "Z-KK": "कुशावर्त कुंड",
                "Z-GT": "गांधी तलाव घाट", "Z-KG": "काळसन घाट", "Z-PV": "पंचवटी", "Z-TP": "तपोवन", "Z-KM": "काळाराम मंदिर मार्ग"}}
CLS = {"hi": {"Normal": "सामान्य", "Moderate": "मध्यम", "High": "अधिक", "Critical": "गंभीर"},
       "mr": {"Normal": "सामान्य", "Moderate": "मध्यम", "High": "जास्त", "Critical": "गंभीर"}}
INTENTS = [
    ("heatmap", ["heat map", "heatmap", "हीट मॅप", "हीट मैप", "हीटमैप", "हीटमॅप", "गर्दीचा नकाशा", "भीड़ का नक्शा"]),
    ("red_zones", ["red band", "red zone", "critical zone", "रेड बँड", "रेड बैंड", "लाल", "रेड झोन", "रेड ज़ोन"]),
    ("nearest", ["nearest", "closest", "जवळच", "नज़दीक", "नजदीक", "सबसे पास"]),
    ("compare", ["compare", "तुलना"]),
    ("alerts", ["alert", "अलर्ट", "सूचना", "इशारा"]),
    ("crowd", ["how crowded", "crowd", "density", "किती गर्दी", "गर्दी", "भीड़", "भीड", "कितनी भीड़"]),
    ("draft", ["gate hold", "close gate", "assign", "गेट बंद", "गेट होल्ड", "काम सोपवा", "टास्क"]),
    ("identity", ["who is", "identify", "face", "कौन है", "कोण आहे", "चेहरा", "चेहरे"]),
]
T = {
    "heatmap": {"en": "Showing the crowd heat map of {place}: {d} people per m², {cls}. Data time {t}, simulated data.",
                "hi": "{place} का हीट मैप दिखा रहे हैं: {d} व्यक्ति प्रति वर्ग मीटर, स्थिति {cls}। डेटा समय {t}, सिम्युलेटेड डेटा।",
                "mr": "{place} चा हीट मॅप दाखवत आहोत: {d} व्यक्ती प्रति चौरस मीटर, स्थिती {cls}. डेटा वेळ {t}, सिम्युलेटेड डेटा."},
    "crowd": {"en": "{place} has about {c} people, {d} per m² ({cls}), trend {tr}% in 10 minutes. Data time {t}, simulated data.",
              "hi": "{place} में लगभग {c} लोग हैं, {d} प्रति वर्ग मीटर ({cls}), 10 मिनट में बदलाव {tr}%। डेटा समय {t}, सिम्युलेटेड डेटा।",
              "mr": "{place} येथे सुमारे {c} लोक आहेत, {d} प्रति चौरस मीटर ({cls}), 10 मिनिटांत बदल {tr}%. डेटा वेळ {t}, सिम्युलेटेड डेटा."},
    "red_none": {"en": "No zone is in the Red band right now. Data time {t}, simulated data.",
                 "hi": "इस समय कोई भी ज़ोन रेड बैंड में नहीं है। डेटा समय {t}, सिम्युलेटेड डेटा।",
                 "mr": "सध्या कोणताही झोन रेड बँडमध्ये नाही. डेटा वेळ {t}, सिम्युलेटेड डेटा."},
    "red": {"en": "Zones in the Red band now: {list}. Data time {t}, simulated data.",
            "hi": "इस समय रेड बैंड में ज़ोन: {list}। डेटा समय {t}, सिम्युलेटेड डेटा।",
            "mr": "सध्या रेड बँडमधील झोन: {list}. डेटा वेळ {t}, सिम्युलेटेड डेटा."},
    "nearest": {"en": "The nearest {kind} to {place} is {name}, about {eta} minutes away. Data time {t}, simulated data.",
                "hi": "{place} के सबसे नज़दीक {kind} {name} है, लगभग {eta} मिनट दूर। डेटा समय {t}, सिम्युलेटेड डेटा।",
                "mr": "{place} जवळची {kind} {name} आहे, सुमारे {eta} मिनिटांवर. डेटा वेळ {t}, सिम्युलेटेड डेटा."},
    "compare": {"en": "Expected peak in AOI-1: today ({d1}) about {p1} people, tomorrow ({d2}) about {p2} people – {diff}% change. Sample footfall, simulated.",
                "hi": "AOI-1 में अपेक्षित अधिकतम भीड़: आज ({d1}) लगभग {p1}, कल ({d2}) लगभग {p2} – {diff}% बदलाव। नमूना आंकड़े, सिम्युलेटेड।",
                "mr": "AOI-1 मधील अपेक्षित कमाल गर्दी: आज ({d1}) सुमारे {p1}, उद्या ({d2}) सुमारे {p2} – {diff}% बदल. नमुना आकडे, सिम्युलेटेड."},
    "alerts": {"en": "{n} open alerts; most severe: {top}. Data time {t}.",
               "hi": "{n} खुले अलर्ट; सबसे गंभीर: {top}। डेटा समय {t}।",
               "mr": "{n} खुले अलर्ट; सर्वात गंभीर: {top}. डेटा वेळ {t}."},
    "draft": {"en": "I have drafted that action for {place}. An operator must confirm it before anything changes.",
              "hi": "{place} के लिए यह कार्रवाई ड्राफ्ट की गई है। कुछ भी बदलने से पहले ऑपरेटर की पुष्टि आवश्यक है।",
              "mr": "{place} साठी ही कृती मसुदा म्हणून तयार केली आहे. काहीही बदलण्यापूर्वी ऑपरेटरची पुष्टी आवश्यक आहे."},
    "identity": {"en": "I can't identify people or answer face queries. I can show crowd, alerts and routes.",
                 "hi": "मैं लोगों की पहचान या चेहरे से जुड़े सवालों का उत्तर नहीं दे सकता। मैं भीड़, अलर्ट और रास्ते दिखा सकता हूँ।",
                 "mr": "मी लोकांची ओळख किंवा चेहऱ्यासंबंधी प्रश्नांची उत्तरे देऊ शकत नाही. मी गर्दी, अलर्ट आणि मार्ग दाखवू शकतो."},
    "ask_place": {"en": "Which ghat or zone do you mean? For example Ramkund, Laxman Kund or Kushavarta.",
                  "hi": "आप किस घाट या ज़ोन की बात कर रहे हैं? जैसे रामकुंड, लक्ष्मण कुंड या कुशावर्त।",
                  "mr": "आपण कोणत्या घाटाबद्दल किंवा झोनबद्दल विचारत आहात? उदा. रामकुंड, लक्ष्मण कुंड किंवा कुशावर्त."},
    "ask_intent": {"en": "Sorry, I did not understand. You can say: show me the heat map of Ramkund ghat.",
                   "hi": "माफ़ कीजिए, समझ नहीं आया। आप कह सकते हैं: रामकुंड घाट का हीट मैप दिखाओ।",
                   "mr": "माफ करा, समजले नाही. आपण म्हणू शकता: रामकुंड घाटाचा हीट मॅप दाखवा."},
}
KIND = {"ambulance": {"en": "ambulance", "hi": "एम्बुलेंस", "mr": "रुग्णवाहिका"}, "Medical": {"en": "medical team", "hi": "मेडिकल टीम", "mr": "वैद्यकीय पथक"},
        "QRT": {"en": "QRT", "hi": "क्यूआरटी", "mr": "क्यूआरटी"}, "Police": {"en": "police team", "hi": "पुलिस टीम", "mr": "पोलीस पथक"}}


def detect_lang(text, hint=None):
    if hint in ("en", "hi", "mr"):
        return hint
    if not DEV.search(text):
        return "en"
    mr = sum(1 for m in MR_MARK if m in text + " ")
    hi = sum(1 for m in HI_MARK if m in text + " ")
    return "mr" if mr > hi else "hi"


def find_place(text):
    tl = text.lower()
    for zid, names in GAZETTEER.items():
        for n in sorted(names, key=len, reverse=True):
            if n in tl:
                return zid
    return None


def find_intent(text):
    tl = text.lower()
    for intent, keys in INTENTS:
        if any(k in tl for k in keys):
            return intent
    return None


def _pname(world, zid, lang):
    return NAMES.get(lang, {}).get(zid) or world.d["zones"][zid]["name"]


def command(world, text, user, lang_hint=None):
    lang = detect_lang(text, lang_hint)
    intent = find_intent(text)
    zid = find_place(text)
    t = world.iso()[11:16]
    actions, draft, data = [], None, {}
    cls = (lambda c: CLS.get(lang, {}).get(c, c))
    if intent == "identity":
        reply = T["identity"][lang]
    elif intent is None and zid:
        intent = "crowd"
    if intent in ("heatmap", "crowd", "nearest", "draft") and not zid:
        reply, intent_out = T["ask_place"][lang], "clarify"
        return _done(world, user, text, lang, intent_out, None, reply, actions, None, {}, clarify=True)
    if intent == "heatmap":
        st = world.zone_state[zid]
        c = world.zone_geom[zid].centroid
        actions = [{"type": "fly", "zone_id": zid, "center": list(to_ll(c.x, c.y)), "zoom": 17.6},
                   {"type": "layer", "layer": "heat", "on": True}, {"type": "panel", "zone_id": zid}]
        data = {"density": round(st["smoothed"], 2), "class": st["cls"], "coverage": st["coverage"], "low_confidence": st.get("low_conf")}
        reply = T["heatmap"][lang].format(place=_pname(world, zid, lang), d=round(st["smoothed"], 2), cls=cls(st["cls"]), t=t)
    elif intent == "crowd":
        st = world.zone_state[zid]
        c = world.zone_geom[zid].centroid
        actions = [{"type": "fly", "zone_id": zid, "center": list(to_ll(c.x, c.y)), "zoom": 17.2}, {"type": "panel", "zone_id": zid}]
        data = {"density": round(st["smoothed"], 2), "count": st["count"], "class": st["cls"], "trend10": round(st["trend10"])}
        reply = T["crowd"][lang].format(place=_pname(world, zid, lang), c=st["count"], d=round(st["smoothed"], 2), cls=cls(st["cls"]),
                                        tr=f"{st['trend10']:+.0f}", t=t)
    elif intent == "red_zones":
        red = [z for z, st in world.zone_state.items() if st.get("risk_color") == "Red" or st["cls"] == "Critical"]
        actions = [{"type": "highlight", "zones": red}, {"type": "layer", "layer": "zones", "on": True}]
        data = {"zones": red}
        reply = (T["red"][lang].format(list=", ".join(_pname(world, z, lang) for z in red), t=t) if red else T["red_none"][lang].format(t=t))
    elif intent == "nearest":
        kind = "ambulance" if re.search(r"ambulance|रुग्णवाहिका|एम्बुलेंस|एंबुलेंस|108", text.lower()) else \
            "QRT" if "qrt" in text.lower() else "Police" if re.search(r"police|पोलीस|पुलिस", text.lower()) else "Medical"
        x, y = world.zone_center(zid)
        r = routing.nearest_resources(world, (x, y), kind, limit=1, avoid_red=(kind == "ambulance"))
        if r:
            actions = [{"type": "fly", "zone_id": zid, "center": list(to_ll(x, y)), "zoom": 16.8},
                       {"type": "route", "geometry": r[0].get("route"), "resource": r[0]["id"]}]
            data = {k: v for k, v in r[0].items() if k not in ("route", "x", "y")}
            reply = T["nearest"][lang].format(kind=KIND[kind][lang], place=_pname(world, zid, lang), name=r[0]["id"], eta=r[0]["eta_min"], t=t)
        else:
            reply = T["ask_intent"][lang]
    elif intent == "compare":
        today = world.settings.get("day_profile", "shahi_snan")
        tomorrow = "parvani" if any(e.get("name", "").startswith("Parvani") for e in world.d["calendar"].values()) else "normal"
        p1 = sum(r["expected_peak"] for r in capacity.calculate(world, day=today) if r["aoi"] == "AOI-1")
        p2 = sum(r["expected_peak"] for r in capacity.calculate(world, day=tomorrow) if r["aoi"] == "AOI-1")
        data = {"today": {"profile": today, "expected_peak": p1}, "tomorrow": {"profile": tomorrow, "expected_peak": p2}}
        reply = T["compare"][lang].format(d1=today.replace("_", " "), d2=tomorrow, p1=f"{p1:,}", p2=f"{p2:,}", diff=f"{(p2 - p1) / max(p1, 1) * 100:+.0f}")
        actions = [{"type": "navigate", "to": "/planning/capacity"}]
    elif intent == "alerts":
        from ..engine import ops
        al = sorted([a for a in world.d["alerts"].values() if a["status"] in ops.OPEN_STATES],
                    key=lambda a: -["Low", "Medium", "High", "Critical"].index(a["severity"]))
        data = {"open": len(al)}
        reply = T["alerts"][lang].format(n=len(al), top=al[0]["title"] if al else "—", t=t)
        actions = [{"type": "navigate", "to": "/alerts"}]
    elif intent == "draft":
        draft = {"kind": "task", "zone_id": zid, "text": text, "needs_confirmation": True, "endpoint": "/api/tasks",
                 "body": {"zone_id": zid, "title": f"Voice request: {text}"[:120], "dept": "Police", "team_type": "Police",
                          "source": "voice avatar (confirmed)", "assign": False}}
        reply = T["draft"][lang].format(place=_pname(world, zid, lang))
    elif intent != "identity":
        return _done(world, user, text, lang, "clarify", zid, T["ask_intent"][lang], [], None, {}, clarify=True)
    return _done(world, user, text, lang, intent, zid, reply, actions, draft, data)


def _done(world, user, text, lang, intent, zid, reply, actions, draft, data, clarify=False):
    db.write_qa(world.tsec, user["id"], f"[voice:{lang}] {text}", reply, [{"intent": intent, "zone": zid, "actions": actions}],
                1.0 if not clarify else 0.0, "voice avatar (on-prem intent + gazetteer)")
    return {"lang": lang, "intent": intent, "zone_id": zid, "reply": reply, "actions": actions, "draft": draft, "data": data,
            "clarify": clarify, "data_time": world.iso(), "sim": True}


# --------------------------------------------------------------------------- on-prem speech-to-text (optional)
_whisper = {"model": None, "error": None}


def stt_available():
    try:
        import faster_whisper  # noqa: F401
        return True
    except Exception:
        return False


def transcribe(audio_bytes, lang_hint=None):
    from ..config import WHISPER_MODEL
    import io
    from faster_whisper import WhisperModel
    if _whisper["model"] is None:
        _whisper["model"] = WhisperModel(WHISPER_MODEL, device="auto", compute_type="int8")
    segs, info = _whisper["model"].transcribe(io.BytesIO(audio_bytes), language=lang_hint if lang_hint in ("en", "hi", "mr") else None)
    text = " ".join(s.text for s in segs).strip()
    return {"text": text, "lang": info.language, "engine": f"faster-whisper ({WHISPER_MODEL}, on-prem)"}
