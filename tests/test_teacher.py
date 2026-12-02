"""The teacher on a fake clock: the counts come on their beats, a lesson
goes from slow to the dance's own tempo."""
import math

import pytest

from ovos_skill_dance_teacher.drawing import DANCES
from ovos_skill_dance_teacher.teacher import Controls, Stopped, Teacher, lesson_plan

from conftest import FakeClock


class Band:
    """A jam band on the fake clock: a grid of bars, a tempo change on the next bar line."""

    def __init__(self, clock, meter=4):
        self.clock, self.meter = clock, meter
        self.calls = []

    def _grid(self, tempo, base):
        beat = 60.0 / tempo
        return {"base": base, "beat": beat, "bar": beat * self.meter}

    def begin(self, dance, tempo, intro):
        self.calls.append(("begin", dance["style"], tempo, intro))
        g = self._grid(tempo, self.clock())
        g["start"] = g["base"] + intro * g["bar"]
        self.g = g
        return dict(g)

    def tempo(self, tempo):
        self.calls.append(("tempo", tempo))
        old = self.g
        nxt = old["base"] + math.ceil((self.clock() - old["base"]) / old["bar"] + 1e-9) * old["bar"]
        g = self._grid(tempo, nxt)
        g["start"] = nxt
        self.g = g
        return dict(g)

    def end(self, finish=True):
        self.calls.append(("end", finish))


class Run:
    def __init__(self, texts, music=True, at=None):
        self.clock = FakeClock()
        self.said, self.shown = [], []
        self.controls = Controls()
        self.at = dict(at or {})
        controls, clock = self.controls, self.clock

        def wait(seconds):
            clock.t += max(seconds, 0.01)
            for when in sorted(self.at):
                if clock.t >= when:
                    getattr(controls, self.at.pop(when))()
            return False
        controls.wait = wait
        self.band = Band(clock, 3) if music else None
        self.teacher = Teacher(texts, DANCES, say=lambda text, wait=True: self.said.append((round(clock.t, 3), text, wait)),
                               show=self.shown.append, controls=controls, clock=clock,
                               music=self.band, pick=lambda o: o[0])

    def counts(self):
        return [(t, text) for t, text, wait in self.said if not wait]

    def texts(self):
        return [text for _t, text, _w in self.said]


def test_a_dance_counted_on_the_beat(texts):
    r = Run(texts["en-US"])
    r.teacher.run("waltz")
    _, style, tempo, intro = r.band.calls[0]
    assert style == "waltz" and tempo == DANCES["waltz"]["tempo"] and intro >= 2
    beat = 60.0 / tempo
    top = [m for m in r.shown if m.get("beat") == beat][0]["start"]
    counts = r.counts()
    assert counts[0] == (round(top - 2 * beat, 3), "Ready, and")
    ones = [t for t, text in counts if text == "1, 2, 3"]
    assert ones[0] == round(top, 3) and ones[1] == round(top + 6 * beat, 3) and len(ones) == 2
    assert (round(top + 3 * beat, 3), "4, 5, 6") in counts
    assert "Now on your own!" in r.texts()
    assert r.band.calls[-1] == ("end", True) and r.said[-1][1] == "Well danced!"


def test_a_lesson_from_slow_to_the_real_tempo(texts):
    r = Run(texts["en-US"])
    r.teacher.lesson("waltz")
    said = r.texts()
    for key in ("watch", "count_slow", "with_band", "full_tempo"):
        assert texts["en-US"]["say"][key] in said, key
    assert "A little faster." in said
    # the step was told while it moved slowly, before any music
    assert said.index(texts["en-US"]["dances"]["waltz"]["how"][0]) < said.index("Now slowly, and I'll count.")
    plan = lesson_plan(DANCES["waltz"])
    tempos = [c[2] if c[0] == "begin" else c[1] for c in r.band.calls if c[0] in ("begin", "tempo")]
    assert tempos == [t for kind, t, _, _ in plan if kind not in ("watch", "count")]
    assert tempos == sorted(tempos) and tempos[0] == DANCES["waltz"]["slow"] and tempos[-1] == DANCES["waltz"]["tempo"]
    assert r.band.calls[-1] == ("end", True)
    # each faster part starts a bar after the band changed its tempo, its counts on the new beat
    dances = [m for m in r.shown if not m.get("frozen")]
    assert [round(60 / m["beat"]) for m in dances][-4:] == tempos[-4:]


def test_slower_goes_back_a_step(texts):
    r = Run(texts["en-US"], at={160.0: "go_slower"})
    r.teacher.lesson("chacha")
    assert "A bit slower." in r.texts()
    tempos = [c[2] if c[0] == "begin" else c[1] for c in r.band.calls if c[0] in ("begin", "tempo")]
    assert any(b < a for a, b in zip(tempos, tempos[1:]))       # it went down once
    assert tempos[-1] == DANCES["chacha"]["tempo"]


def test_pause_and_continue(texts):
    r = Run(texts["en-US"], at={105.0: "pause", 112.0: "resume"})
    r.teacher.run("salsa")
    said = r.texts()
    assert "Paused. Say continue when you're ready." in said and "Let's go on." in said
    begins = [c for c in r.band.calls if c[0] == "begin"]
    assert len(begins) == 2 and ("end", False) in r.band.calls      # the band stopped, and began again


def test_a_line_dance_is_counted_in(texts):
    r = Run(texts["da-DK"])
    r.teacher.run("line_dance")
    beat = 60.0 / DANCES["line_dance"]["tempo"]
    top = [m for m in r.shown if m.get("count_in")][0]["start"]
    counts = r.counts()
    assert counts[0] == (round(top - 4 * beat, 3), "5, 6, 7, 8")
    assert (round(top, 3), "vine til højre") in counts


def test_without_music_on_the_clock(texts):
    r = Run(texts["en-US"], music=False)
    r.teacher.lesson("salsa")
    assert any(text == "5, 6, 7" for _, text, _ in r.said) and r.said[-1][1] == "Well danced!"


def test_stop(texts):
    r = Run(texts["en-US"], at={110.0: "stop"})
    with pytest.raises(Stopped):
        r.teacher.run("chacha")
    assert ("end", False) in r.band.calls                 # the music stops too, at once


def test_the_follower_hears_how_theirs_goes(texts):
    r = Run(texts["en-US"])
    r.teacher.part = "follower"
    r.teacher.lesson("salsa")
    assert texts["en-US"]["say"]["follower_how"] in r.texts()
    r = Run(texts["en-US"])
    r.teacher.part = "follower"
    r.teacher.run("line_dance")                         # no follower in a line dance
    assert texts["en-US"]["say"]["follower_how"] not in r.texts()


def test_emkay_calls_the_square_dance(texts):
    from ovos_skill_dance_teacher.drawing import set_calls
    r = Run(texts["da-DK"])
    r.teacher.set_calls = set_calls
    r.teacher.lesson("square_dance")
    said = r.texts()
    assert texts["da-DK"]["say"]["walk_through"] in said
    assert said.count("Promenade, go all the way home") == 2              # the walk-through, and with the band
    beat = 60.0 / DANCES["square_dance"]["tempo"]
    top = [m for m in r.shown if m.get("beat") == beat][0]["start"]
    assert (round(top + 6 * beat, 3), "All join hands and circle left") in r.counts()
    r = Run(texts["en-US"])
    r.teacher.set_calls = set_calls
    r.teacher.run("lanciers")
    assert "Head couples cross over" in r.texts() and "And back to your places" in r.texts()
