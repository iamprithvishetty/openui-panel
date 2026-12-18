"""Canned answers, so the device and the desk simulator work with no key.

Each answer is real OpenUI Lang for the panel's library. The model path
replaces this when OPENUI_API_KEY is set; keeping it means the box still
answers when the wifi is down, which on a bench is most of the time.
"""
from __future__ import annotations

ANSWERS = {
    "usb": '''root = Screen([head, warn, list], gap: 1)
head = Header("USB will not enumerate", subtitle: "DVT-2 · 3 things to check, in order")
warn = Callout(title: "Check the underside first", value: "The CC pull-downs are on the back of this board and a rework can lift them.", tone: "warn")
list = Card([rows], title: "In order", gap: 1)
rows = Table(columns: ["#", "check", "expect"], rows: [["1", "VBUS at TP4", "4.75-5.25 V"], ["2", "CC1, CC2", "5.1 k each"], ["3", "3V3 at TP7", "3.30 V"]], align: ["right", "left", "left"])''',
    "brownout": '''root = Screen([head, trace, note], gap: 1)
head = Header("Brownout on transmit", subtitle: "DVT-2 · known droop on this build")
trace = Card([spark, kv], title: "VBUS during a burst", gap: 1)
spark = Spark(data: [5.0, 4.98, 4.99, 4.6, 4.55, 4.7, 4.95, 5.0], tone: "bad")
kv = KV(rows: [{key: "droop", value: "40 ms"}, {key: "limit", value: "4.75 V"}])
note = Callout(title: "Try the cable first", value: "A shorter, thicker cable fixes this in most of the cases we have logged.", tone: "info")''',
    "sensor": '''root = Screen([head, list], gap: 1)
head = Header("Every channel reads zero", subtitle: "EVT-3 · reference or bus")
list = Card([b], title: "In order", gap: 1)
b = Bullets(items: ["VREF at TP15, expect 2.50 V", "Probe SDA and SCL during a read", "Confirm the address strap matches the firmware"])''',
}


def answer_for(text: str) -> str:
    t = (text or "").lower()
    if "usb" in t or "enumerat" in t:
        return ANSWERS["usb"]
    if "brown" in t or "reset" in t or "reboot" in t or "radio" in t:
        return ANSWERS["brownout"]
    if "sensor" in t or "zero" in t or "adc" in t:
        return ANSWERS["sensor"]
    return ANSWERS["usb"]
