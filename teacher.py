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

"""The teacher: a dance lesson, or just a dance, in time.

Nothing here knows about OVOS. The skill hands in how to say something,
how to show the dance (a "motion": which dance, from when, how fast - the
skill draws its frames on the clock), the music and a Controls object.

A lesson goes:

1. watch: the step slowly, without music, while Emkay tells how it goes;
2. counted: slowly, Emkay counting, still without music;
3. with the band, at the tempo to learn it at, counted;
4. a little faster each time (the band changes its tempo on a bar line);
5. the whole dance at its real tempo, on your own - and a last chord.

"Slower" goes back a step, "again" does this step once more, "pause"
holds until "continue". A dance without the lesson is the last steps
only: with the band, counted at first, then on your own.

Calm mode (``calm=True``, ovos-teacher-core's per-learner setting): the plan
is said first ("First we watch. Then …"), the watching is slower and twice,
the same words every time, a warning before the band starts, before it gets
faster and before the last time round, and no big last chord.

Timing: every count is put on the clock from the music's bar lines (or
the clock's, without music) - not after the speech - so the counting
keeps the pace of the music and the picture even when the voice is a
little slow.
"""
import math
import random
import re
import threading
import time


class Stopped(Exception):
    """Stop was asked for."""


class Again(Exception):
    """This part once more."""


class Slower(Exception):
    """Back a step: slower."""


class Paused(Exception):
    """Pause was asked for."""


class Controls:
    """What is asked for while a dance runs. Every request wakes the teacher."""

    def __init__(self):
        self.wake = threading.Event()
        self.stopped = False
        self.again = False
        self.slower = False
        self.paused = False

    def _set(self, name, value=True):
        setattr(self, name, value)
        self.wake.set()

    def stop(self):
        self._set("stopped")

    def do_again(self):
        self._set("again")

    def go_slower(self):
        self._set("slower")

    def pause(self):
        self._set("paused")

    def resume(self):
        self._set("paused", False)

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


def find_tour(utterance, words):
    """Which tour of a dance in tours the utterance names ("first tour",
    "tour 3"), from the language's ordinals; None if it names none."""
    tours = words.get("tours") or []
    utt = f" {normalize(utterance)} "
    for n, word in enumerate(tours, 1):
        if f" {normalize(word)} " in utt:
            return n
    for n in range(1, len(tours) + 1):
        if f" {n} " in utt:
            return n
    return None


def join_list(items, word):
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    return f"{', '.join(items[:-1])} {word} {items[-1]}"


#: rounds counted aloud in a dance without the lesson; then one word to dance on your own
COUNTED_ROUNDS = 2
#: beats of lead-in at least (the band's intro is whole bars, at least this long)
LEAD_IN_BEATS = 6
#: the watching step and the first counted one, this much of the tempo to learn at
WATCH_SPEED, COUNT_SPEED = 0.6, 0.8
#: calm mode: the watching slower, and twice round
CALM_WATCH_SPEED, CALM_WATCH_ROUNDS = 0.5, 2
#: the parts danced to the music (or counted on the clock) - what counts as reached
DANCED = ("band", "faster", "routine", "dance", "set")
#: the tempo steps from the tempo to learn at up to the dance's own
FASTER_STEPS = 2
MIN_TEMPO = 40


def meter_of(dance):
    return int(dance.get("meter", 3 if dance.get("style") in ("waltz", "viennese_waltz") else 4))


def lesson_plan(dance, calm=False):
    """The lesson's parts: (kind, tempo, rounds, counted rounds). A dance in
    a set (square dance, the lanciers): a walk-through, slowly without
    music, the caller calling - then with the band. Calm: the watching
    slower, and twice."""
    slow, full = int(dance.get("slow") or dance["tempo"]), int(dance["tempo"])
    if dance.get("kind") == "set":
        rounds = int(dance.get("rounds", 1))
        return [("walk", max(MIN_TEMPO, round(slow * COUNT_SPEED)), 1, 1), ("set", full, rounds, rounds)]
    watch = (max(MIN_TEMPO, round(slow * CALM_WATCH_SPEED)), CALM_WATCH_ROUNDS) if calm else \
        (max(MIN_TEMPO, round(slow * WATCH_SPEED)), 1)
    plan = [("watch", watch[0], watch[1], 0),
            ("count", max(MIN_TEMPO, round(slow * COUNT_SPEED)), 1, 1),
            ("band", slow, 2, 2)]
    if full > slow:
        for k in range(1, FASTER_STEPS + 1):
            tempo = round(slow + (full - slow) * k / (FASTER_STEPS + 1))
            plan.append(("faster", tempo, 2, 1))
    plan.append(("routine", full, int(dance.get("rounds", 4)), 0))
    return plan


def dance_plan(dance):
    """Just the dance: with the band at its own tempo, counted at first (a
    set: called all through)."""
    if dance.get("kind") == "set":
        rounds = int(dance.get("rounds", 1))
        return [("set", int(dance["tempo"]), rounds, rounds)]
    return [("dance", int(dance["tempo"]), int(dance.get("rounds", 4)), COUNTED_ROUNDS)]


class Teacher:
    def __init__(self, texts, dances, *, say, show, controls, clock=time.monotonic,
                 music=None, count_aloud=True, pick=None, voice_ahead=0.0, calm=False):
        """
        Args:
            texts: the language's dance.json.
            dances: the dances (drawing.DANCES).
            say: say(text, wait=True) - wait=False returns at once (a count).
            show: show(motion) - motion: {"dance", "start" (the clock's time of
                beat 0), "beat" (seconds), "count_in" ([counts] before beat 0),
                "frozen" (true: stand still)}.
            music: an object with begin(dance, tempo, intro) -> grid or None,
                tempo(tempo) -> grid or None (a new tempo on the next bar line)
                and end(); a grid is {"base" (the clock's time of a bar line),
                "beat", "bar", "start" (when the dance may begin: after the
                intro, or on the bar the new tempo begins)}. None: no music.
            voice_ahead: seconds a count is said early (a slow voice).
            calm: calm mode (see the module's doc).
        """
        self.texts, self.dances = texts, dances
        self._say, self._show = say, show
        self.controls = controls
        self._clock = clock
        self.music = music
        self.count_aloud = count_aloud
        self._pick = pick or random.choice
        self.voice_ahead = voice_ahead
        self.set_calls = None        # (dance, words) -> the caller's calls, for a dance in a set
        self.part = "leader"         # the part shown: "leader", "follower" or "both" (couple dances)
        self._grid = None            # the band's beat grid while it plays
        self._tempo = None           # the band's tempo now
        self.status = {}
        self.calm = calm
        self._plan = None            # (parts, the part now) - shown as dots in calm mode
        self.reached = 0             # the fastest tempo danced all through, to the music or the count
        self.completed = False       # the lesson (or the dance) went all the way through

    # -- small pieces ------------------------------------------------------

    def check(self):
        c = self.controls
        if c.stopped:
            raise Stopped()
        if c.paused:
            raise Paused()
        if c.again:
            c.again = False
            raise Again()
        if c.slower:
            c.slower = False
            raise Slower()

    def phrase(self, key, **values):
        """A line from the language's dance.json. Calm: its ``calm_<key>`` if
        there is one, and always the first way of saying it."""
        say = self.texts["say"]
        text = say.get("calm_" + key, say[key]) if self.calm else say[key]
        if isinstance(text, list):
            text = text[0] if self.calm else self._pick(text)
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

    def show(self, motion):
        """Show a motion - in calm mode with the lesson's plan (dots on the screen)."""
        if self.calm and self._plan:
            motion = dict(motion, plan=self._plan)
        self._show(motion)

    def _ready(self, dance_id):
        self.show({"dance": dance_id, "start": self._clock() + 3600, "beat": 1.0, "frozen": True})

    # -- music ---------------------------------------------------------------

    def _band(self, dance, tempo, intro):
        """The band at `tempo`: started, or its tempo changed. The grid, or None."""
        if not self.music:
            return None
        if self._grid is None:
            self._grid = self.music.begin(dance, tempo, intro)
        elif self._tempo != tempo:
            self._grid = self.music.tempo(tempo) or self._grid
        else:                          # the same tempo: from the next bar line
            g = self._grid
            now = self._clock()
            nxt = g["base"] + math.ceil((now - g["base"]) / g["bar"] + 1e-9) * g["bar"]
            self._grid = dict(g, start=nxt)
        self._tempo = tempo if self._grid else None
        return self._grid

    def _silence(self, finish=False):
        if self._grid is not None and self.music:
            self.music.end(finish)
        self._grid, self._tempo = None, None

    # -- a lesson, or a dance ---------------------------------------------------

    def lesson(self, dance_id):
        self._run(dance_id, lesson_plan(self.dances[dance_id], self.calm), lesson=True)

    def run(self, dance_id):
        self._run(dance_id, dance_plan(self.dances[dance_id]), lesson=False)

    def _calm_plan(self, dance, lesson):
        """Calm mode: what is going to happen, said first."""
        if not lesson:
            return self.phrase("calm_plan_dance")
        return self.phrase("calm_plan_set" if dance.get("kind") == "set" else "calm_plan")

    def _run(self, dance_id, plan, lesson):
        dance = self.dances[dance_id]
        words = self.texts["dances"].get(dance_id) or self.texts["dances"][dance["tour_of"]]
        if dance.get("kind") == "set":            # the caller's calls
            if self.set_calls:
                words = dict(words, calls=self.set_calls(dance, words))
        self.reached, self.completed = 0, False
        self._plan = (len(plan), 0)
        self._ready(dance_id)
        self.say(self.phrase("intro", name=words["name"]))
        if self.calm:
            self.say(self._calm_plan(dance, lesson))
        if not lesson:
            for line in self._how(dance, words):
                self.say(line)
        i = 0
        try:
            while i < len(plan):
                kind, tempo, rounds, counted = plan[i]
                self.status = {"dance": dance_id, "part": kind, "tempo": tempo}
                self._plan = (len(plan), i)
                try:
                    self._part(dance_id, dance, words, kind, tempo, rounds, counted, lesson)
                    if kind in DANCED:
                        self.reached = max(self.reached, tempo)
                    i += 1
                except Again:
                    self._say(self.phrase("again"), True)
                except Slower:
                    back = max(0, i - 1)
                    if kind not in ("watch", "count") and plan[back][0] in ("watch", "count"):
                        back = i               # with the band: not back to no music - the band slower
                        plan = plan[:i] + [(kind, max(MIN_TEMPO, round(tempo * 0.88)), rounds, counted)] + plan[i + 1:]
                    i = back
                    self._say(self.phrase("slower"), True)
                except Paused:
                    self._silence()
                    self._ready(dance_id)
                    self._say(self.phrase("paused"), True)
                    while self.controls.paused and not self.controls.stopped:
                        self.controls.wait(1.0)
                    if self.controls.stopped:
                        raise Stopped()
                    self._say(self.phrase("continue"), True)
        finally:
            # calm: no big last chord - the music just stops, as it said it would
            self._silence(finish=not self.controls.stopped and not self.calm)
        self.status = {}
        self.completed = True
        self._plan = (len(plan), len(plan))
        self._ready(dance_id)
        self.say(self.phrase("well_done"))

    def _how(self, dance, words):
        """How it goes - and, for the follower of a couple dance, how theirs differs."""
        lines = list(words["how"])
        if self.part != "leader" and dance.get("follower"):
            lines.append(self.phrase("follower_how"))
        return lines

    def _part(self, dance_id, dance, words, kind, tempo, rounds, counted, lesson_part=False):
        meter = meter_of(dance)
        beats = dance["beats"]
        count_in = words.get("count_in")
        if kind in ("watch", "count", "walk"):
            self._silence()
            beat = 60.0 / tempo
            if kind == "watch":
                # the step slowly, while Emkay tells how it goes
                self.say(self.phrase("watch"))
                start = self._clock() + beat
                self.show({"dance": dance_id, "start": start, "beat": beat})
                for line in self._how(dance, words):
                    self.say(line)
                done = math.ceil(max(1.0, (self._clock() - start) / (beats * beat)) - 1e-9)
                self.until(start + max(rounds, done) * beats * beat)
                self._ready(dance_id)
                return
            self.say(self.phrase("walk_through" if kind == "walk" else "count_slow"))
            top = self._clock() + LEAD_IN_BEATS * beat
        else:
            intro = max(2, math.ceil(LEAD_IN_BEATS / meter))
            first = self._grid is None
            say_first = {"band": "with_band", "faster": "faster", "routine": "full_tempo",
                         "set": "full_tempo" if lesson_part else None}.get(kind)
            warned = False
            if first and say_first:
                self.say(self.phrase(say_first))
            elif first:
                self.say(self.phrase("ready"))
            elif say_first and self.calm:
                # calm: the warning before the band gets faster, not as it does
                self.say(self.phrase(say_first))
                warned = True
            grid = self._band(dance, tempo, intro)
            if grid:
                beat = grid["beat"]
                top = grid["start"]
                if not first:          # a breather: say what comes, the dance from the bar after
                    if say_first and not warned:
                        self.say(self.phrase(say_first), wait=False)
                    top += max(grid["bar"], 2 * beat if not count_in else 4 * beat)
            else:
                beat = 60.0 / tempo
                if not first and say_first and not warned:
                    self.say(self.phrase(say_first), wait=False)
                top = self._clock() + LEAD_IN_BEATS * beat
        self.show({"dance": dance_id, "start": top, "beat": beat,
                   "count_in": ["5", "6", "7", "8"] if count_in else []})
        if count_in:
            self.until(top - 4 * beat - self.voice_ahead)
            if self.count_aloud:
                self.say(count_in, wait=False)
        else:
            self.until(top - 2 * beat - self.voice_ahead)
            self.say(self.phrase("go"), wait=False)
        calls = [(float(at), text) for at, text in words.get("calls", [])]
        for r in range(rounds):
            self.status["round"] = r + 1
            if kind == "dance" and r == counted and r > 0 and rounds > counted:
                self.until(top + r * beats * beat - beat - self.voice_ahead)
                self.say(self.phrase("on_your_own"), wait=False)
            elif r == 0 and kind == "routine":
                self.until(top - self.voice_ahead)
                self.say(self.phrase("on_your_own"), wait=False)
            elif self.calm and kind in ("routine", "dance") and r == rounds - 1 and r > 0:
                # calm: no surprise when it ends - "last time round, then the music stops"
                self.until(top + r * beats * beat - beat - self.voice_ahead)
                self.say(self.phrase("calm_last"), wait=False)
            for at, text in calls:
                self.until(top + (r * beats + at) * beat - self.voice_ahead)
                if self.count_aloud and r < counted:
                    self.say(text, wait=False)
        self.until(top + rounds * beats * beat)
