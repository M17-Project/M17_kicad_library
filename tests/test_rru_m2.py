"""The RF cards and the RPU socket share a custom 67-contact Key E pinout."""

from m17lib.cli import ROOT
from m17lib.sexpr import find, find_all, parse

CONTACTS = set(range(1, 76)) - set(range(24, 32))
CARDS = ("RRU_RF_Card_2230", "RRU_RF_Card_2242")
SOCKET = "RRU_RF_Socket_TE_2199230-4"


def pads(name):
    path = ROOT / "footprints" / "M17_Connectors.pretty" / f"{name}.kicad_mod"
    return find_all(parse(path.read_text()), "pad")


def xy(pad):
    return tuple(float(str(v)) for v in find(pad, "at")[1:3])


def test_rru_pinout():
    library = parse((ROOT / "base-symbols/M17_Base_Connectors.kicad_sym").read_text())
    symbols = {s[1]: s for s in find_all(library, "symbol")}
    expected = dict.fromkeys((1, 7, 18, 33, 39, 45, 51, 57, 63, 69, 75), "GND")
    expected.update(dict.fromkeys((2, 4, 72, 74), "+3V3"))
    expected.update({
        71: "+5V", 73: "+5V", 8: "I2S_BCLK", 10: "I2S_WS", 12: "I2S_RX", 14: "I2S_TX",
        9: "SPI_SCK", 11: "SPI_MOSI", 13: "SPI_MISO", 22: "UART_RX", 32: "UART_TX",
        38: "ID_SD", 40: "ID_SC", 42: "RF_TX_EN", 46: "RF_RX_EN", 48: "RF_PPS",
        50: "REF_10M", 58: "RF_SDA", 60: "RF_SCL",
    })
    gpio = (15, 16, 17, 19, 20, 21, 23, 54, 56, 62, 3, 5, 6, 34, 35, 36, 37,
            41, 43, 44, 47, 49, 52, 53, 55, 59, 61, 64, 65, 66, 67, 68, 70)
    expected.update({pin: f"GPIO{i}" for i, pin in enumerate(gpio)})
    assert set(expected) == CONTACTS
    for name in ("RRU_RF_Card", "RRU_RF_Socket"):
        pins = [p for u in find_all(symbols[name], "symbol") for p in find_all(u, "pin")]
        names = {find(p, "number")[1]: find(p, "name")[1] for p in pins}
        assert len(names) == len(pins)
        if name == "RRU_RF_Socket":
            assert names.pop("MP") == "MP"
        assert names == {str(k): v for k, v in expected.items()}
        assert all(str(p[1]) == "passive" for p in pins)


def test_rru_mating_geometry():
    # TE 2199230 drawing B3, sheet 3. Both footprints viewed from above.
    socket = pads(SOCKET)
    holes = {xy(p): float(str(find(p, "drill")[1])) for p in socket if not p[1]}
    assert holes == {
        (-10, 1.5): 1.1, (10, 1.5): 1.6,
        (0, 29.75): 2.2, (0, 41.75): 2.2,
    }
    assert all(str(p[2]) == "np_thru_hole" for p in socket if not p[1])
    assert sorted(xy(p) for p in socket if p[1] == "MP") == [(-10.35, -3), (10.35, -3)]
    contacts = {int(p[1]): p for p in socket if p[1].isdigit()}
    assert set(contacts) == CONTACTS and len(socket) == 73
    for card in CARDS:
        fingers = pads(card)
        assert len(fingers) == 67 and {int(p[1]) for p in fingers} == CONTACTS
        for pad in fingers:
            n = int(pad[1])
            odd = n % 2
            x = -9.25 + (n - 1) * 0.25
            assert xy(contacts[n]) == (x, -3.775 if odd else 3.775)
            assert find(contacts[n], "layers")[1] == "F.Cu"
            # The card rotates 180 degrees in the PCB plane when inserted.
            assert xy(pad) == (-x, 2.75 if odd else 2.5)
            assert find(pad, "layers")[1] == ("F.Cu" if odd else "B.Cu")

def test_rru_card_previews_line_up_with_standoff_holes():
    directory = ROOT / "footprints" / "M17_Connectors.pretty"
    socket = parse((directory / f"{SOCKET}.kicad_mod").read_text())
    for name in CARDS:
        length = name[-4:]
        model = next(m for m in find_all(socket, "model") if m[1].endswith(f"_{length}.step"))
        offset = find(find(model, "offset"), "xyz")
        assert float(str(find(find(model, "rotate"), "xyz")[3])) == 180
        card = parse((directory / f"{name}.kicad_mod").read_text())
        notch = next(arc for arc in find_all(card, "fp_arc")
                     if str(find(arc, "start")[1]) == "1.75" and str(find(arc, "end")[1]) == "-1.75")
        y = -float(str(offset[2])) - float(str(find(notch, "start")[2]))
        assert (float(str(offset[1])), y) in {xy(p) for p in pads(SOCKET) if not p[1]}
