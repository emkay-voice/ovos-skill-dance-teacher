"""The teacher on a fake clock: the counts come on their beats."""
from ovos_skill_dance_teacher.drawing import DANCES
from ovos_skill_dance_teacher.teacher import Controls, Stopped, Teacher

from conftest import FakeClock


class Run:
    def __init__(self, texts, music=True, stop_at=None):
        self.clock = FakeClock()
        self.said, self.shown = [], []
        self.controls = Controls()
        self.stop_at = stop_at
        controls, clock = self.controls, self.clock

        def wait(seconds):
            clock.t += max(seconds, 0.01)
            if self.stop_at is not None and clock.t >= self.stop_at:
                controls.stopped = True
            return False
        controls.wait = wait
        self.music_calls = []

        def begin(dance, tempo, intro):
            self.music_calls.append((dance["style"], tempo, intro))
            beat = 60.0 / tempo
            return {"top": self.clock() + intro * 3 * beat, "beat": beat, "bar": 3 * beat} if music else None

        self.ended = []
        self.teacher = Teacher(texts, DANCES, say=lambda text, wait=True: self.said.append((round(clock.t, 3), text, wait)),
                               show=self.shown.append, controls=controls, clock=clock,
                               music=(begin, lambda: self.ended.append(clock.t)), pick=lambda o: o[0])


def test_a_waltz_counted_on_the_beat(texts):
    r = Run(texts["en-US"])
    r.teacher.run("waltz")
    style, tempo, intro = r.music_calls[0]
    assert style == "waltz" and tempo == DANCES["waltz"]["slow"] and intro >= 2
    beat = 60.0 / tempo
    dance = [m for m in r.shown if m.get("beat") == beat][0]
    top = dance["start"]
    counts = [(t, text) for t, text, wait in r.said if not wait]
    assert counts[0] == (round(top - 2 * beat, 3), "Ready, and")
    ones = [t for t, text in counts if text == "1, 2, 3"]
    fours = [t for t, text in counts if text == "4, 5, 6"]
    assert ones[0] == round(top, 3) and fours[0] == round(top + 3 * beat, 3)
    assert ones[1] == round(top + 6 * beat, 3)
    assert len(ones) == 2                               # two rounds counted, then on your own
    assert any(text == "Now on your own!" for _, text in counts)
    assert r.ended and r.said[-1][1] == "Well danced!"


def test_a_line_dance_is_counted_in(texts):
    r = Run(texts["da-DK"])
    r.teacher.run("line_dance")
    beat = 60.0 / DANCES["line_dance"]["slow"]
    top = [m for m in r.shown if m.get("count_in")][0]["start"]
    counts = [(t, text) for t, text, wait in r.said if not wait]
    assert counts[0] == (round(top - 4 * beat, 3), "5, 6, 7, 8")
    assert (round(top, 3), "vine til højre") in counts


def test_without_music_on_the_clock(texts):
    r = Run(texts["en-US"], music=False)
    r.teacher.run("salsa")
    assert not r.ended
    assert any(text == "5, 6, 7" for _, text, _ in r.said)


def test_stop(texts):
    r = Run(texts["en-US"], stop_at=110.0)
    try:
        r.teacher.run("chacha")
        assert False, "it should stop"
    except Stopped:
        pass
    assert r.ended                                      # the music stops too
