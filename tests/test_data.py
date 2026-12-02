"""The dances and the languages: every dance adds up, every language has it all."""
import json
import math
import xml.dom.minidom

import pytest

from ovos_skill_dance_teacher.drawing import DANCES, _round_end, frame, sheet, state_at

from conftest import LANGS, ROOT

STYLES = {"waltz", "viennese_waltz", "polka", "chacha", "salsa", "rumba", "country", "quadrille", "swing", "tango",
          "march", "pop", "rock", "blues", "funk", "disco", "reggae", "bossa"}


STEPS = sorted(k for k, d in DANCES.items() if d.get("kind") != "set")
SETS = sorted(k for k, d in DANCES.items() if d.get("kind") == "set")


@pytest.mark.parametrize("did", STEPS)
def test_every_dance_adds_up(did):
    d = DANCES[did]
    assert d["style"] in STYLES and 40 <= d["slow"] <= d["tempo"] <= 220
    assert set(d["start"]) == {"L", "R"} and d["weight"] in ("L", "R")
    for s in d["steps"]:
        assert 0 <= s["at"] < d["beats"] and s["foot"] in ("L", "R") and s["count"]
    # a round ends where the next can begin: the feet back about where they started
    end, _weight, _last = _round_end(d)
    tx, ty = d["travel"]                     # a dance that travels ends that much further on
    slack = 1.0 if tx or ty else 0.6
    for foot in ("L", "R"):
        assert abs(end[foot][0] - d["start"][foot][0] - tx) <= slack, foot
        assert abs(end[foot][1] - d["start"][foot][1] - ty) <= slack, foot
    # the two feet never land on top of each other (as the dancer feels them, turning or not)
    own = dict(d, wall_turn=0)
    for rnd in range(2):
        for s in d["steps"]:
            st = state_at(own, rnd * d["beats"] + s["at"] + 1e-6)
            (lx, ly, _), (rx, ry, _) = st["feet"]["L"], st["feet"]["R"]
            assert abs(lx - rx) > 0.15 or abs(ly - ry) > 0.3, (did, s)


@pytest.mark.parametrize("did", sorted(DANCES))
def test_every_frame_is_a_picture(did):
    d = DANCES[did]
    for b in [-1, -0.5] + [k / 3 for k in range(int(d["beats"] * 3 * 2))]:
        for mirror in (True, False):
            svg = frame(did, b, mirror=mirror)
            xml.dom.minidom.parseString(svg)
            assert "<animate" not in svg
    xml.dom.minidom.parseString(frame(did, 1.0, feet_only=True, count_in="7"))


def test_the_foot_moves_on_its_count():
    d = DANCES["waltz"]
    assert state_at(d, 0.0)["landed"]["count"] == "1"
    on_way = state_at(d, 0.8)
    assert on_way["moving"]["count"] == "2" and on_way["feet"]["R"][2] > 0      # the right foot in the air
    assert state_at(d, 1.0)["feet"]["R"][:2] == (1.2, 1.1)
    assert state_at(d, 7.0)["landed"]["count"] == "2"                           # the second round


def test_mirrored_or_not():
    a, b = frame("waltz", 0.5, mirror=True), frame("waltz", 0.5, mirror=False)
    assert a != b
    # the counts are written the right way round either way
    assert ">1<" in a and ">1<" in b


def test_the_docs_sheet_is_up_to_date():
    xml.dom.minidom.parseString(sheet())
    assert (ROOT / "docs" / "steps.svg").read_text(encoding="utf-8") == sheet(), "run python tools/draw.py"


def test_every_language_has_every_dance(texts):
    keys = set(texts["en-US"]["say"])
    for lang in LANGS:
        t = texts[lang]
        assert set(t["say"]) == keys, lang
        assert set(t["dances"]) == set(DANCES), lang
        for did, words in t["dances"].items():
            assert words["name"] and words["names"] and len(words["how"]) >= 1, (lang, did)
            for at, text in words["calls"]:
                assert 0 <= at < DANCES[did]["beats"] and text, (lang, did)
            assert bool(words.get("count_in")) == bool(DANCES[did].get("count_in")), (lang, did)
        for key in ("intro",):
            assert "{name}" in t["say"][key]
        assert "{list}" in t["say"]["which"] and "{list}" in t["say"]["list"]


def test_locales_have_the_same_files():
    names = {f.name for f in (ROOT / "locale" / "en-US").iterdir()}
    for lang in LANGS:
        assert {f.name for f in (ROOT / "locale" / lang).iterdir()} == names, lang
        meta = json.loads((ROOT / "locale" / lang / "skill.json").read_text(encoding="utf-8"))
        assert meta["examples"] and meta["description"] and meta["author"] == "emkay-voice"


def test_a_name_finds_its_dance(texts):
    from ovos_skill_dance_teacher.teacher import find_dance
    assert find_dance("teach me the waltz", texts["en-US"]) == "waltz"
    assert find_dance("let's dance the cha-cha", texts["en-US"]) == "chacha"
    assert find_dance("lær mig linedance", texts["da-DK"]) == "line_dance"
    assert find_dance("lad os danse cha-cha-cha", texts["da-DK"]) == "chacha"
    assert find_dance("bring mir Walzer bei", texts["de-DE"]) == "waltz"
    assert find_dance("teach me the jive", texts["en-US"]) == "jive"
    assert find_dance("lad os danse rumba", texts["da-DK"]) == "rumba"
    assert find_dance("une polka", texts["fr-FR"]) == "polka"
    assert find_dance("teach me the viennese waltz", texts["en-US"]) == "viennese_waltz"   # not just the waltz
    assert find_dance("lær mig wienervals", texts["da-DK"]) == "viennese_waltz"
    assert find_dance("lær mig firevægs linedance", texts["da-DK"]) == "four_wall"
    assert find_dance("lær mig kontradans", texts["da-DK"]) == "contra"
    assert find_dance("lær mig wienervalsens drejninger", texts["da-DK"]) == "viennese_turns"
    assert find_dance("teach me the viennese waltz turns", texts["en-US"]) == "viennese_turns"
    assert find_dance("the weather", texts["en-US"]) is None


def test_control_panel_page_is_translated():
    page = json.loads((ROOT / "controlpanel.json").read_text())
    keys = set()

    def walk(value):
        if isinstance(value, dict):
            for v in value.values():
                walk(v)
        elif isinstance(value, list):
            for v in value:
                walk(v)
        elif isinstance(value, str) and value.startswith("dance."):
            keys.add(value)
    walk(page)
    assert len(keys) >= 15
    for lang in LANGS:
        strings = json.loads((ROOT / "locale" / lang / "controlpanel.json").read_text())
        assert keys <= set(strings), (lang, keys - set(strings))
    assert (ROOT / "controlpanel.svg").stat().st_size < 16 * 1024 and (ROOT / "icon.png").is_file()
    assert page["pictures"] == "images"
    for did in DANCES:
        assert (ROOT / "images" / f"{did}.svg").read_text(encoding="utf-8") == frame(did, -1), "run python tools/draw.py"


def test_the_follower_mirrors_the_leader():
    w = DANCES["waltz"]["follower"]
    first = w["steps"][0]
    assert first["foot"] == "R" and first["to"] == (0.4, -1.1) and first["count"] == "1"   # back with the right
    assert w["start"] == {"R": (0.4, 0), "L": (-0.4, 0)} and w["weight"] == "L"
    assert "follower" not in DANCES["line_dance"]                                          # danced alone
    for did, d in DANCES.items():
        if did in SETS:
            continue
        for part in ("follower", "both"):
            svg = frame(did, 1.3, part=part)
            xml.dom.minidom.parseString(svg)
            assert ("#ff5c9a" in svg) == ("follower" in d), (did, part)


def test_a_dance_that_travels_moves_on_and_the_floor_follows():
    d = DANCES["tango"]
    assert state_at(d, 0.1)["feet"]["L"][:2] == (-0.4, 1.0)
    assert state_at(d, 8.0 + 1e-6)["feet"]["L"][:2] == (-0.4, 4.0)            # round two: 3 foot lengths on
    a, b = frame("tango", 0.5), frame("tango", 16.5)
    assert 'clip-path="url(#floor12)"' in a
    xml.dom.minidom.parseString(b)
    f = DANCES["tango"]["follower"]
    assert f["travel"] == (0, -3.0)                                          # the follower goes backwards


@pytest.mark.parametrize("did", SETS)
def test_a_set_dance_comes_home(did):
    from ovos_skill_dance_teacher.drawing import SET_MOVES, _home, _move_at, set_state
    d = DANCES[did]
    assert d["style"] in STYLES and d["moves"]
    home = _home(d.get("formation", "square"))
    pos = list(home)
    for m in d["moves"]:
        assert m["move"] in SET_MOVES and m["beats"] % 2 == 0
        pos = [_move_at(m["move"], pos, i, 1.0, m["pairs"]) for i in range(8)]
    if any(m["move"] == "progress" for m in d["moves"]):       # a contra moves on: everyone at a place in the lines
        assert sorted(round(y, 3) for _x, y in pos) == sorted(round(y, 3) for _x, y in home)
        assert pos != home                                     # you have moved along the line
    else:
        for (x, y), (hx, hy) in zip(pos, home):
            assert abs(x - hx) < 1e-6 and abs(y - hy) < 1e-6      # everyone home at the end
    for b in range(0, int(d["beats"]), 3):
        xml.dom.minidom.parseString(frame(did, b + 0.5))
        assert all(math.hypot(x, y) < 3 for x, y in set_state(d, b + 0.5)["pos"])    # inside the square


def test_the_lanciers_is_called_in_every_language(texts):
    from ovos_skill_dance_teacher.drawing import set_calls
    d = DANCES["lanciers"]
    keys = {m["move"] for m in d["moves"] if not m["starts_tour"]} | {"again"} | {f"tour{n}" for n in range(1, 6)}
    for lang in LANGS:
        words = texts[lang]["dances"]["lanciers"]
        assert keys <= set(words["moves"]), lang
        assert len(set_calls(d, words)) == len(d["moves"])
    square = set_calls(DANCES["square_dance"], texts["da-DK"]["dances"]["square_dance"])
    assert square[2] == (6.0, "All join hands and circle left")                 # called in English, two beats early


def test_a_dance_that_turns_shows_where_the_screen_is():
    from ovos_skill_dance_teacher.drawing import _angle
    d = DANCES["four_wall"]
    assert _angle(d, 1, 0) == 90 and _angle(d, 0, 15) == 0                  # a quarter turn a round, at its end
    v = DANCES["viennese_waltz"]
    assert _angle(v, 0, 3) == 45                                           # turning all through
    a, b = frame("four_wall", 2.0), frame("four_wall", 18.0)
    assert "<rect" in a and a != b                                         # the compass, turned
    xml.dom.minidom.parseString(frame("viennese_waltz", 7.3, mirror=False))


def test_the_lanciers_has_five_tours_each_coming_home(texts):
    from ovos_skill_dance_teacher.drawing import TOURS, _home, _move_at, set_calls
    from ovos_skill_dance_teacher.teacher import find_tour
    assert sorted(TOURS) == [f"lanciers_{n}" for n in range(1, 6)]
    for tid, t in TOURS.items():
        pos = _home()
        for m in t["moves"]:
            pos = [_move_at(m["move"], pos, i, 1.0) for i in range(8)]
        assert all(abs(x - hx) < 1e-6 and abs(y - hy) < 1e-6 for (x, y), (hx, hy) in zip(pos, _home())), tid
    assert sum(t["beats"] for t in TOURS.values()) == DANCES["lanciers"]["beats"]
    words = texts["da-DK"]["dances"]["lanciers"]
    assert set_calls(TOURS["lanciers_3"], words)[0] == (0.0, "Tredje tur – Les Moulinets")
    assert find_tour("lær mig lanciers første tur", words) == 1
    assert find_tour("lanciers tur 4", words) == 4
    assert find_tour("lær mig lanciers", words) is None
    for lang in LANGS:
        assert len(texts[lang]["dances"]["lanciers"]["tours"]) == 5
