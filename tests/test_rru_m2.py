"""The RF cards and the socket share a custom 67-contact Key E pinout."""

import re

from m17lib.cli import ROOT
from m17lib.parts import valid_datasheet
from m17lib.sexpr import find, find_all, parse

CONTACTS = set(range(1, 76)) - set(range(24, 32))
CARDS = ("RRU_RF_Card_2230", "RRU_RF_Card_2242", "RRU_RF_Card_2260")
SOCKET = "RRU_RF_Socket_TE_2199230-4"


def pads(name):
    path = ROOT / "footprints" / "M17_Connectors.pretty" / f"{name}.kicad_mod"
    return find_all(parse(path.read_text()), "pad")


def xy(pad):
    return tuple(float(str(v)) for v in find(pad, "at")[1:3])


def test_rru_pinout():
    library = parse((ROOT / "base-symbols/M17_Base_Connectors.kicad_sym").read_text())
    symbols = {s[1]: s for s in find_all(library, "symbol")}
    expected = dict.fromkeys((3, 4, 9, 10, 15, 16, 21, 22, 32, 33, 36, 39,
                              40, 45, 48, 56, 59, 63, 67, 70, 71), "GND")
    expected.update(dict.fromkeys((1, 2), "+3V3"))
    expected.update(dict.fromkeys((72, 73, 74, 75), "+5V"))
    expected.update({
        5: "ID_SD", 7: "ID_SC", 6: "RF_SDA", 8: "RF_SCL", 11: "RF_RESET",
        12: "UART_RX", 14: "UART_TX", 17: "RF_TX_EN", 19: "RF_RX_EN",
        38: "I2S_BCLK", 42: "I2S_RX", 44: "I2S_TX", 46: "I2S_WS",
        51: "SPI_MOSI", 53: "SPI_MISO", 61: "SPI_SCK", 65: "REF_10M", 69: "RF_PPS",
        41: "USB_D+", 43: "USB_D-",
    })
    gpio = (13, 18, 20, 23, 34, 35, 37, None, None, 49, 50, 52, 60, 62, 47, 54,
            58, 64, 66, 68, 55, 57)
    alternates = {
        34: "I2S_MCLK", 41: "I2S_RX2", 43: "I2S_TX2", 47: "SPI_CS1", 49: "SPI_CS0",
        51: "SPI_IO0", 53: "SPI_IO1", 55: "SPI_IO2", 57: "SPI_IO3",
    }
    expected.update({pin: f"GPIO{i}" for i, pin in enumerate(gpio) if pin})
    assert set(expected) == CONTACTS
    for name in ("RRU_RF_Card", "RRU_RF_Socket"):
        pins = [p for u in find_all(symbols[name], "symbol") for p in find_all(u, "pin")]
        names = {find(p, "number")[1]: find(p, "name")[1] for p in pins}
        assert len(names) == len(pins)
        if name == "RRU_RF_Socket":
            assert names.pop("MP") == "MP"
        assert names == {str(k): v for k, v in expected.items()}
        assert all(str(p[1]) == "passive" for p in pins)
        # Each supply is one visible pin with the other contacts stacked under it, side by side on the top.
        at = {find(p, "number")[1]: tuple(float(str(v)) for v in find(p, "at")[1:]) for p in pins}
        visible = {find(p, "number")[1] for p in pins if find(p, "hide") is None}
        assert {at[n] for n in ("1", "2")} == {(0, 48.26, 270)}
        assert {at[n] for n in ("72", "73", "74", "75")} == {(5.08, 48.26, 270)}
        assert {"1", "72"} <= visible and not {"2", "73", "74", "75"} & visible
        assert len({at[n] for n in visible}) == len(visible)

        assert {
            int(find(p, "number")[1]): alt[1] for p in pins for alt in find_all(p, "alternate")
        } == alternates

    sheet = "${KIPRJMOD}/lib/docs/rru-rf-interface.html"
    for name in (*CARDS, SOCKET):
        path = ROOT / "footprints" / "M17_Connectors.pretty" / f"{name}.kicad_mod"
        props = find_all(parse(path.read_text()), "property")
        assert {p[1]: p[2] for p in props}["Datasheet"] == sheet
        functions = {int(p[1]): find(p, "pinfunction")[1] for p in pads(name) if p[1].isdigit()}
        assert functions == {k: f"{v}_{k}" for k, v in expected.items()}

    assert valid_datasheet(sheet)
    assert not valid_datasheet("${KIPRJMOD}/lib/docs/../test.html")
    assert not valid_datasheet("${KIPRJMOD}/lib/docs/missing.html")
    doc = (ROOT / "docs/rru-rf-interface.html").read_text()
    rows = [re.findall(r"<td>(.*?)</td>", row) for row in doc.splitlines() if row.startswith('<tr id="p')]
    assert len(rows) == len(CONTACTS)
    assert {int(r[0]): r[2] for r in rows} == expected
    assert {int(r[0]): r[3] for r in rows if r[3] != "—"} == alternates
    generated = parse((ROOT / "symbols/M17_Mechanical.kicad_sym").read_text())
    parts = [s for s in find_all(generated, "symbol") if s[1].startswith("RRU-RF-")]
    assert len(parts) == len(CARDS) + 1
    for part in parts:
        assert {f[1]: f[2] for f in find_all(part, "property")}["Datasheet"] == sheet


def test_rru_mating_geometry():
    # TE 2199230 drawing B3, sheet 3. Both footprints viewed from above.
    socket = pads(SOCKET)
    holes = {xy(p): float(str(find(p, "drill")[1])) for p in socket if not p[1]}
    assert holes == {
        (-10, 1.5): 1.1, (10, 1.5): 1.6,
        (0, 29.75): 2.2, (0, 41.75): 2.2, (0, 59.75): 2.2,
    }
    assert all(str(p[2]) == "np_thru_hole" for p in socket if not p[1])
    assert sorted(xy(p) for p in socket if p[1] == "MP") == [(-10.35, -3), (10.35, -3)]
    contacts = {int(p[1]): p for p in socket if p[1].isdigit()}
    assert set(contacts) == CONTACTS and len(socket) == 74
    for card in CARDS:
        fingers = pads(card)
        assert len(fingers) == 67 and {int(p[1]) for p in fingers} == CONTACTS
        for pad in fingers:
            n = int(pad[1])
            odd = n % 2
            x = -9.25 + (n - 1) * 0.25
            assert xy(contacts[n]) == (x, -3.775 if odd else 3.775)
            assert find(contacts[n], "layers")[1] == "F.Cu"
            # The library footprints use opposite local X axes. Both face up.
            assert xy(pad) == (-x, 2.75 if odd else 2.5)
            assert find(pad, "layers")[1] == ("F.Cu" if odd else "B.Cu")

def test_rru_card_previews_line_up_with_standoff_holes():
    directory = ROOT / "footprints" / "M17_Connectors.pretty"
    socket = parse((directory / f"{SOCKET}.kicad_mod").read_text())
    for name in CARDS:
        length = name[-4:]
        model = next(m for m in find_all(socket, "model") if m[1].endswith(f"_{length}.step"))
        offset = find(find(model, "offset"), "xyz")
        rotation = find(find(model, "rotate"), "xyz")
        assert tuple(float(str(axis)) for axis in rotation[1:]) == (0, 0, 180)
        card = parse((directory / f"{name}.kicad_mod").read_text())
        notch = next(arc for arc in find_all(card, "fp_arc")
                     if str(find(arc, "start")[1]) == "1.75" and str(find(arc, "end")[1]) == "-1.75")
        y = -float(str(offset[2])) - float(str(find(notch, "start")[2]))
        assert y == int(length[-2:]) - 0.25
        assert (float(str(offset[1])), y) in {xy(p) for p in pads(SOCKET) if not p[1]}


def test_rru_socket_silk_text_turns_with_the_drawing():
    # KiCad keeps footprint text upright by default. On a rotated socket the labels would
    # then turn 180 degrees against the drawing. "unlocked" turns them with the footprint.
    path = ROOT / "footprints" / "M17_Connectors.pretty" / f"{SOCKET}.kicad_mod"
    texts = [t for t in find_all(parse(path.read_text()), "fp_text") if find(t, "layer")[1] == "F.SilkS"]
    assert texts and all(find(t, "unlocked") is not None for t in texts)
