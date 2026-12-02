# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The teacher: dances one dance's basic step with you, in time.

Nothing here knows about OVOS. The skill hands in how to say something,
how to show the dance (a "motion": which dance, from when, how fast - the
skill draws its frames on the clock), the music and a Controls object.

Timing: the dance starts on the music's top (the bar after the band's
intro), and every count is put on the clock from there - not after the
speech - so the counting keeps the pace of the music and the picture even
when the voice is a little slow. Emkay counts the first rounds aloud (the
dance's own counts: "one, two, three", "two, three, cha-cha-cha"), then
lets you dance on your own; the picture keeps counting.
"""
import math
import random
import re
import threading
import time


class Stopped(Exception):
    """Stop was asked for."""


class Again(Exception):
    """Start the dance again."""


class Controls:
    """What is asked for while a dance runs. Every request wakes the teacher."""

    def __init__(self):
        self.wake = threading.Event()
        self.stopped = False
        self.again = False

    def stop(self):
        self.stopped = True
        self.wake.set()

    def do_again(self):
        self.again = True
        self.wake.set()

    def wait(self, seconds):
        woken = self.wake.wait(seconds) if seconds > 0 else self.wake.is_set()
        self.wake.clear()
        return woken


def normalize(text):
    text = str(text or "").lower().replace("-", " ")
    return " ".join(re.sub(r"[^\w ]", " ", text).split())


def find_dance(utterance, texts):
    """The dance the utterance names (the longest name found), or None."""
    utt = f" {normalize(utterance)} "
    best, best_len = None, 0
    for dance_id, words in texts["dances"].items():
        for name in [words["name"]] + list(words.get("names", [])):
            name = normalize(name)
            if name and f" {name} " in utt and len(name) > best_len:
                best, best_len = dance_id, len(name)
    return best


def join_list(items, word):
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} {word} {items[-1]}"


#: rounds counted aloud; then one word to dance on your own, then quiet
COUNTED_ROUNDS = 2
#: beats of lead-in at least (the band's intro is whole bars, at least this long)
LEAD_IN_BEATS = 6


class Teacher:
    def __init__(self, texts, dances, *, say, show, controls, clock=time.monotonic,
                 music=None, count_aloud=True, pick=None, voice_ahead=0.0):
        """
        Args:
            texts: the language's dance.json.
            dances: the dances (drawing.DANCES).
            say: say(text, wait=True) - wait=False returns at once (a count).
            show: show(motion) - motion: {"dance", "start" (the clock's time of
                beat 0), "beat" (seconds), "count_in" ([counts] before beat 0),
                "frozen" (a clock time to stand still at) or none}.
            music: (begin, end): begin(dance, tempo, intro_bars) starts the
                band and returns {"top" (clock time the intro ends), "beat",
                "bar"} or None; end() lets it end on a last chord.
            voice_ahead: seconds a count is said early (a slow voice).
        """
        self.texts, self.dances = texts, dances
        self._say, self._show = say, show
        self.controls = controls
        self._clock = clock
        self._begin, self._end = music or (lambda dance, tempo, intro: None, lambda: None)
        self.count_aloud = count_aloud
        self._pick = pick or random.choice
        self.voice_ahead = voice_ahead
        self.status = {}

    # -- small pieces ------------------------------------------------------

    def check(self):
        c = self.controls
        if c.stopped:
            raise Stopped()
        if c.again:
            c.again = False
            raise Again()

    def phrase(self, key, **values):
        text = self.texts["say"][key]
        if isinstance(text, list):
            text = self._pick(text)
        text = text.format(**values)
        return text[:1].upper() + text[1:]

    def say(self, text, wait=True):
        self.check()
        if text:
            self._say(text, wait)
        self.check()

    def until(self, deadline):
        while True:
            self.check()
            left = deadline - self._clock()
            if left <= 0:
                return
            self.controls.wait(left)

    # -- a dance -------------------------------------------------------------

    def run(self, dance_id):
        dance = self.dances[dance_id]
        words = self.texts["dances"][dance_id]
        self._show({"dance": dance_id, "start": self._clock() + 3600, "beat": 1.0})     # ready, still
        self.say(self.phrase("intro", name=words["name"]))
        for line in words["how"]:
            self.say(line)
        while True:
            try:
                self._dance(dance_id, dance, words)
                break
            except Again:
                self._end()
                self._say(self.phrase("again"), True)
        self.status = {}
        self._show({"dance": dance_id, "start": self._clock() + 3600, "beat": 1.0})
        self.say(self.phrase("well_done"))

    def _dance(self, dance_id, dance, words):
        tempo = int(dance.get("slow") or dance["tempo"])
        meter = int(dance.get("meter", 3 if dance.get("style") in ("waltz", "viennese_waltz") else 4))
        intro = max(2, math.ceil(LEAD_IN_BEATS / meter))
        self.say(self.phrase("ready"))
        music = None
        try:
            music = self._begin(dance, tempo, intro)
            if music:
                beat, top = music["beat"], music["top"]
            else:
                beat = 60.0 / tempo
                top = self._clock() + LEAD_IN_BEATS * beat
            count_in = words.get("count_in")
            counts = ["5", "6", "7", "8"] if count_in else []
            self._show({"dance": dance_id, "start": top, "beat": beat, "count_in": counts})
            # the lead-in: "five, six, seven, eight" (a line dance) or "ready ... and"
            if count_in:
                self.until(top - 4 * beat - self.voice_ahead)
                if self.count_aloud:
                    self.say(count_in, wait=False)
            else:
                self.until(top - 2 * beat - self.voice_ahead)
                self.say(self.phrase("go"), wait=False)
            rounds = int(dance.get("rounds", 4))
            calls = [(float(at), text) for at, text in words.get("calls", [])]
            beats = dance["beats"]
            for r in range(rounds):
                self.status = {"dance": dance_id, "round": r + 1, "of": rounds}
                if r == COUNTED_ROUNDS and rounds > COUNTED_ROUNDS + 1:
                    self.until(top + r * beats * beat - beat - self.voice_ahead)
                    self.say(self.phrase("on_your_own"), wait=False)
                for at, text in calls:
                    self.until(top + (r * beats + at) * beat - self.voice_ahead)
                    if self.count_aloud and r < COUNTED_ROUNDS:
                        self.say(text, wait=False)
            self.until(top + rounds * beats * beat)
        finally:
            if music:
                self._end()
