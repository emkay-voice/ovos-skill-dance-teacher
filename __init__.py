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

"""Dance teacher: learn to dance at home, by voice, with the steps on the
screen and the jam band playing along.

"teach me the waltz" is a lesson: the step slowly while Emkay tells how
it goes, then counted, then with the band - a little faster each time - up
to the dance's own tempo. "Let's dance the cha-cha" just dances it, with
the band. Footprints that light up on the beat, a dancing figure, and Emkay
counting the dance's own counts. "Slower", "again", "pause", "continue",
"mirror it", "just the feet" and "stop" while it runs. Made for Emkay, works on any
OpenVoiceOS. See README.md.

It is one of the teacher family on ovos-teacher-core (TeacherSkill), but it
teaches its own way - the beat, the footprints, the figure and the band
(teacher.py) - so there is no engine contract and no "I show you, we do it
together, you try". What it takes from teacher-core: the shared learners and
its section in the staff room (learning.py), the safety layer, calm mode, the
teacher pipeline and the catalogue (subject.voc, topic_<dance>.voc), answers
through answer_question ("what is a waltz?") and the shared control panel.
"""
import base64
import threading
import time
from os.path import dirname, join

from ovos_bus_client.message import Message
from ovos_teacher_core import report
from ovos_teacher_core.answer import Answer
from ovos_teacher_core.engine import Topic
from ovos_teacher_core.skill import TeacherSkill
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler

from . import learning
from .drawing import DANCES, TOURS, dance_by_id, frame, set_calls
from .teacher import Controls, Stopped, Teacher, find_dance, find_tour, join_list, meter_of

BUS = "ovos.dance_teacher."
STEP_MSG = BUS + "step"
ENDED_MSG = BUS + "ended"
#: how often the picture gets a new frame (seconds)
FRAME_SECONDS = 0.12
#: the music under the dance, this loud (0-1)
MUSIC_VOLUME = 0.4
DEFAULTS = {
    "count_aloud": True,
    "music": True,
    "mirror": True,
    "music_volume": 40,
    "voice_ahead": 0.15,
    "part": "leader",
}
CONTROLS = ("mirror", "feet", "again", "slower", "pause", "resume", "follower", "leader", "both")


class _Band:
    """The jam band, as the teacher sees it: begin, tempo, end."""

    def __init__(self, skill):
        self.begin, self.tempo, self.end = skill._band_begin, skill._band_tempo, skill._band_end


class DanceTeacherSkill(TeacherSkill):
    teacher_id = "dance"           # learning.TEACHER_ID; written out, so the catalogue can read it
    answer_seconds = 30            # quiet seconds before a reminder (ovos-patient-listening)
    #: a dance answer beats a general one ("what is a waltz?" - the steps, and a lesson)
    QA_CONF_DANCE = 0.85

    @classproperty
    def runtime_requirements(self):
        # everything is on the device: no network needed at any time
        return RuntimeRequirements(
            internet_before_load=False, network_before_load=False,
            requires_internet=False, requires_network=False,
            no_internet_fallback=True, no_network_fallback=True)

    def __init__(self, *args, **kwargs):
        # before OVOSSkill's own setup: OVOS may ask can_converse early
        self._running = None
        self._dancer = None              # the Teacher (teacher.py) while a dance runs
        self._quiet_stop = False         # stopped by the safety layer: nothing more is said or kept
        self._controls = Controls()
        self._lock = threading.Lock()
        self._gui_shown = False
        self._film = None
        self._film_id = 0
        self._film_lock = threading.Lock()
        self._last_frame = None
        self._clock = time.monotonic
        self._music = False
        self._mirror = True
        self._feet_only = False
        self._part = "leader"
        super().__init__(*args, **kwargs)

    # -- what teacher-core needs to know ------------------------------------

    def make_engines(self):
        return []                      # no engines: the dance teacher teaches its own way

    def make_topics(self):
        # every dance - so the teacher pipeline, the catalogue and school time know them
        return [Topic(dance_id, "p4", "a") for dance_id in DANCES]

    @property
    def curriculum_dir(self):
        return join(dirname(__file__), "curriculum")     # none: a dance has no levels to load

    def make_progress(self, path, owner):
        return learning.DanceProgress(path, owner=owner)

    def initialize(self):
        super().initialize()
        for msg_type, handler in (("dances", self.handle_panel_dances),
                                  ("lesson", self.handle_panel_lesson),
                                  ("start", self.handle_panel_start),
                                  ("stop", self.handle_panel_stop)):
            self.add_event(BUS + msg_type, handler)
        # teacher-core's shared learners list, under this page's own prefix (the
        # control panel only lets a page send messages that start with it)
        for name, handler in (("learners", self.handle_panel_learners), ("report", self.handle_panel_report),
                              ("staffroom", self.handle_panel_staffroom), ("calm", self.handle_panel_calm)):
            self.add_event(BUS + name, handler)
        if self.pipeline_on():
            # the teacher pipeline hears "teach me the waltz" first; what it
            # leaves ("a dance lesson" said some other way) still reaches the
            # dance teacher's own intent, as before
            self.register_intent_file("lesson.intent", self.handle_lesson)

    # -- settings and language ---------------------------------------------

    def _setting(self, key):
        return self.settings.get(key, DEFAULTS[key])

    def _flag(self, key):
        value = self._setting(key)
        if isinstance(value, str):
            return value.strip().lower() not in ("false", "0", "no", "off", "")
        return bool(value)

    def _texts(self):
        return self.resources.load_json_file("dance.json")

    # -- the screen: the dance as frames, on the clock -----------------------

    def _show(self, motion):
        """Show the dance: frames drawn on the clock - the footprints and
        the figure where they are at this moment - a few times a second, so
        it moves on every screen."""
        self.bus.emit(Message(STEP_MSG, {"dance": motion["dance"], "running": self._running}))
        self._keep_active()
        with self._film_lock:
            self._film_id += 1
            self._film = {"id": self._film_id, **motion}
        self.gui["title"] = ""
        self.gui["caption"] = ""
        self.gui["fill"] = "PreserveAspectFit"
        self.gui["background_color"] = "#000000"
        self._next_frame(self._film_id)
        if not self._gui_shown:
            self.gui.show_page("SYSTEM_ImageFrame", override_idle=True)
            self._gui_shown = True

    def _beat_now(self, film):
        return (self._clock() - film["start"]) / film["beat"]

    def _next_frame(self, film_id):
        with self._film_lock:
            film = self._film
            if not film or film["id"] != film_id:
                return
            beat = self._beat_now(film)
            dance = dance_by_id(film["dance"])
            count_in = None
            counts = film.get("count_in") or []
            if counts and -len(counts) <= beat < 0:
                count_in = counts[int(beat + len(counts))]
            svg = frame(dance, beat, mirror=self._mirror, feet_only=self._feet_only, count_in=count_in,
                        part=self._part, plan=film.get("plan"))
            data = "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")
            # it moves while the dance is on (and stands ready before it)
            more = beat < dance["beats"] * int(dance.get("rounds", 4)) + 1 and film["start"] - self._clock() < 600
        if data != self._last_frame:
            self._last_frame = data
            self.gui["image"] = data
        if more:
            self._later(FRAME_SECONDS, self._next_frame, film_id)

    def _redraw(self):
        """Draw the frame now (mirrored or not, the figure or not)."""
        with self._film_lock:
            film_id = self._film["id"] if self._film else None
            self._last_frame = None
        if film_id is not None:
            self._next_frame(film_id)

    def _later(self, seconds, fn, *args):
        timer = threading.Timer(seconds, fn, args)
        timer.daemon = True
        timer.start()

    def _keep_active(self):
        """What is said goes to the teacher first (mirror, again ...) while it runs."""
        activate = getattr(self, "activate", None)
        if activate:
            try:
                activate()
            except Exception:
                pass

    def _end_screen(self, dance_id):
        self.bus.emit(Message(ENDED_MSG, {"dance": dance_id}))
        with self._film_lock:
            self._film_id += 1
            self._film = None
        if self._quiet_stop:          # the helpline is on the screen now: it stays
            self._gui_shown = False
            self._last_frame = None
            return
        if self._gui_shown:
            self._gui_shown = False
            self._last_frame = None
            self.gui.release()

    # -- speech --------------------------------------------------------------

    def _say_line(self, text, wait=True):
        self.speak(text, wait=wait)

    # -- music: the jam band plays the dance ----------------------------------

    def _grid(self, data):
        """The band's beat grid on the teacher's clock (the band's is the wall clock)."""
        beat = 60.0 / float(data["tempo"])
        bar = beat * int(data.get("beats_per_bar", 4))
        base = float(data["bar_start"]) - time.time() + self._clock()
        return {"base": base, "beat": beat, "bar": bar}

    def _band_begin(self, dance, tempo, intro):
        """The jam band plays the dance's style at `tempo`, after `intro`
        bars; the dance starts on its top. None: no music (no jam band, no
        MIDI instrument, or not wanted) - the teacher counts on the clock."""
        if not self._flag("music"):
            return None
        try:
            volume = max(0.0, min(1.0, float(self._setting("music_volume")) / 100))
        except (TypeError, ValueError):
            volume = MUSIC_VOLUME
        data = {"style": dance["style"], "tempo": tempo, "intro": intro, "volume": volume, "steady": True,
                "tune": "any", "lang": self.lang, "source": self.skill_id}
        answer = self.bus.wait_for_response(Message("ovos.jamband.background.start", data),
                                            "ovos.jamband.background.start.response", timeout=5)
        data = answer.data if answer else {}
        if not data.get("ok"):
            return None
        grid = self._grid(data)
        grid["start"] = grid["base"] + float(data.get("top_start", data["bar_start"])) - float(data["bar_start"])
        self._music = True
        return grid

    def _band_tempo(self, tempo):
        """The band a little faster (or slower) from the next bar line: the
        new grid, its start the bar the new tempo begins on. None if the
        band didn't answer (it plays on as it was)."""
        if not self._music:
            return None
        answer = self.bus.wait_for_response(Message("ovos.jamband.background.tempo", {"tempo": tempo}),
                                            "ovos.jamband.background.tempo.response", timeout=3)
        data = answer.data if answer else {}
        if not data.get("ok"):
            return None
        grid = self._grid(data)
        grid["start"] = float(data.get("change_start", data["bar_start"])) - time.time() + self._clock()
        return grid

    def _band_end(self, finish=True):
        if self._music:
            self.bus.emit(Message("ovos.jamband.background.stop", {"finish": finish, "source": self.skill_id}))
        self._music = False

    # -- a dance ---------------------------------------------------------------

    def _start(self, dance_id, lesson=False):
        texts = self._texts()
        with self._lock:
            if self._running:
                self.speak(texts["say"]["busy"])
                return
            self._running = dance_id
            self._controls = Controls()
            self._quiet_stop = False
        self._mirror = self._flag("mirror")
        self._feet_only = False
        part = str(self._setting("part")).lower()
        self._part = part if part in ("leader", "follower", "both") else "leader"
        try:
            voice_ahead = max(0.0, min(1.5, float(self._setting("voice_ahead"))))
        except (TypeError, ValueError):
            voice_ahead = DEFAULTS["voice_ahead"]
        calm = self._calm_now()          # the learner's calm mode, set in the control panel
        dancer = self._dancer = Teacher(texts, {**DANCES, **TOURS}, say=self._say_line, show=self._show,
                                        controls=self._controls, clock=self._clock, music=_Band(self),
                                        count_aloud=self._flag("count_aloud"), voice_ahead=voice_ahead,
                                        calm=calm)
        dancer.part = self._part
        dancer.set_calls = set_calls
        completed = False
        try:
            (dancer.lesson if lesson else dancer.run)(dance_id)
            completed = True
        except Stopped:
            pass
        finally:
            self._band_end(finish=completed and not calm)
            self._end_screen(dance_id)
            if not self._quiet_stop:
                self._keep(dance_id, dancer, lesson)
            with self._lock:
                self._running = None
                self._dancer = None

    def _keep(self, dance_id, dancer, lesson):
        """How far the learner came, in the shared learners file and the staff
        room - only when someone is learning on this device ("it's Sofie now");
        nobody is asked who it is in the middle of wanting to dance."""
        try:
            self.progress.reload()
            learner = self.progress.learner()
            dance = {**DANCES, **TOURS}[dance_id]
            dance_id = dance.get("tour_of") or dance_id      # a tour of the lanciers is the lanciers
            if not learner or dance_id not in DANCES:
                return
            self.progress.danced(learner, dance_id, dancer.reached, DANCES[dance_id]["tempo"], self._part,
                                 lesson, dancer.completed)
            self.publish_sections([learner])
        except Exception as err:  # noqa: BLE001 - the dance is over; keeping it must never fail loudly
            self.log.warning(f"dance teacher: could not keep the progress: {err!r}")

    def _names(self, texts, ids):
        return [texts["dances"][i]["name"] for i in ids]

    # lesson.intent is registered by teacher-core's TeacherSkill (and by
    # initialize when the teacher pipeline is on): the teacher pipeline sends
    # its requests - lesson, explain, quick, quiz, review, school time -
    # through these same handlers
    def handle_lesson(self, message):
        self._from(message, lesson=True)

    def handle_explain(self, message):
        self._from(message, lesson=True)

    def handle_quick(self, message):
        # "shall we practise the cha-cha?": just dance it
        self._from(message, lesson=False)

    def handle_quiz(self, message):
        # dancing has no quiz: a lesson
        self._from(message, lesson=True)

    def handle_demo(self, message):
        self.handle_list(message)

    @intent_handler("dance.intent")
    def handle_dance(self, message):
        self._from(message, lesson=False)

    def _named(self, message, texts):
        """The dance asked for: the pipeline's topic (an id or its words), or
        the dance named in the sentence."""
        topic = (message.data or {}).get("topic") or ""
        if topic in DANCES:
            return topic
        return find_dance(topic, texts) or find_dance((message.data or {}).get("utterance", ""), texts)

    def _from(self, message, lesson):
        texts = self._texts()
        dance_id = self._named(message, texts)
        data = message.data or {}
        if dance_id is None and not data.get("utterance") and not data.get("topic") \
                and data.get("mode") in ("school", "review", None):
            # school time, or a review: no dance named, so the learner's next one
            learner = self.progress.learner()
            if learner:
                dance_id = learning.next_dance(learner, DANCES)
        if dance_id is None:
            names = join_list(self._names(texts, DANCES), texts["say"]["or"])
            self.speak(texts["say"]["which"].format(list=names), wait=True)
            answer = self.ask_patiently(reminders=1)   # heard without the wake word (not during the music)
            dance_id = find_dance(answer, texts) if answer else None
        if dance_id is None:
            self.speak(texts["say"]["unknown"])
            return
        tour = find_tour(message.data.get("utterance", ""), texts["dances"][dance_id])
        if tour and f"{dance_id}_{tour}" in TOURS:          # "the lanciers, first tour"
            dance_id = f"{dance_id}_{tour}"
        self._start(dance_id, lesson)

    @intent_handler("list.intent")
    def handle_list(self, message):
        texts = self._texts()
        names = join_list(self._names(texts, DANCES), texts["say"]["and"])
        self.speak(texts["say"]["list"].format(list=names))

    # -- the control panel's page ----------------------------------------------

    def handle_panel_dances(self, message):
        """The dances, each with its picture, how it goes and its tempos."""
        texts = self._texts()
        items = []
        for dance_id, dance in DANCES.items():
            words = texts["dances"][dance_id]
            items.append({"id": dance_id, "name": words["name"][:1].upper() + words["name"][1:],
                          "text": " ".join(words["how"]), "picture": f"{dance_id}.svg",
                          "tempo": int(dance["tempo"]), "slow": int(dance.get("slow") or dance["tempo"]),
                          "style": dance["style"]})
        self.bus.emit(message.response({"items": items, "running": self._running or ""}))

    def _panel_start(self, message, lesson):
        dance_id = (message.data or {}).get("id")
        if dance_id not in DANCES:
            self.bus.emit(message.response({"error": "unknown dance"}))
            return
        if self._running:
            self.bus.emit(message.response({"error": "busy"}))
            return
        threading.Thread(target=self._start, args=(dance_id, lesson), daemon=True).start()
        self.bus.emit(message.response({"started": dance_id, "lesson": lesson}))

    def handle_panel_lesson(self, message):
        self._panel_start(message, True)

    def handle_panel_start(self, message):
        self._panel_start(message, False)

    def handle_panel_stop(self, message):
        self.bus.emit(message.response({"stopped": self.stop()}))

    # -- answers: "what is a waltz?", "how is the cha-cha counted?" ------------------

    def answer_question(self, utterance):
        """A question about one of the dances - teacher-core's answer hook, in
        OVOS' common query beside Wikipedia: how it goes, how it is counted,
        with its picture, and "shall we practise it?" afterwards (then_lesson)."""
        texts = self._texts()
        dance_id = find_dance(utterance, texts)
        if dance_id is None:
            return None
        counted = self.voc_match(utterance, "counted")
        if not (counted or any(self.asks(utterance, kind) for kind in ("what", "how", "tell"))):
            return None
        return self.dance_answer(dance_id, counted)

    def dance_answer(self, dance_id, counted=False):
        texts = self._texts()
        r = self._teacher().renderer
        dance, words = DANCES[dance_id], texts["dances"][dance_id]
        name = words["name"][:1].upper() + words["name"][1:]
        a = Answer(name, drawing={"kind": "svg", "svg": self._picture(dance_id)}, conf=self.QA_CONF_DANCE)
        data = {"name": words["name"], "tempo": int(dance["tempo"])}
        if counted:
            calls = [text for _at, text in words.get("calls") or []]
            if dance.get("kind") == "set" or not calls:
                a.add(r.pair("qa_counted_set", data))
            else:
                a.add(r.pair("qa_counted", {**data, "counts": " – ".join(calls)}))
        else:
            key = "qa_what_set" if dance.get("kind") == "set" else "qa_what_3" if meter_of(dance) == 3 else "qa_what"
            a.add(r.pair(key, data))
            for line in words["how"]:
                a.add(line)
        # "shall we practise the waltz?" - then_lesson starts the dance's own lesson
        a.offer, a.then = "qa_offer_lesson", "lesson"
        a.offer_data = {"topic": words["name"], "eid": dance_id}
        return a

    def _picture(self, dance_id):
        with open(join(dirname(__file__), "images", f"{dance_id}.svg"), encoding="utf-8") as f:
            return f.read()

    def then_lesson(self, data):
        """Yes to "shall we practise it?" after an answer: the dance's own lesson."""
        dance_id = data.get("lesson_engine") or (data.get("offer_data") or {}).get("eid")
        if dance_id in DANCES:
            self._start(dance_id, lesson=True)

    # -- the staff room: which dances, at which tempo, in which part --------------------

    def section(self, learner):
        r = self._teacher().renderer
        return learning.section(learner, DANCES, self._texts(), r.line, r.line("subject"))


    def handle_panel_learners(self, message):
        r = self._teacher().renderer
        texts = self._texts()
        rows = []
        for name in self.progress.names():
            ln = self.progress.learner(name)
            done = learning.mine(ln)
            topics = [f'{texts["dances"][d]["name"]} {done[d].get("tempo", 0)}/{DANCES[d]["tempo"]}'
                      for d in DANCES if d in done]
            grade = r.line(f'grade_{ln["grade"]}') + (f' · {r.line("calm_mode_name")}' if ln.get("calm") else "")
            rows.append({"name": ln["name"], "grade": grade, "topics": ", ".join(topics), "totals": ""})
        self.bus.emit(message.response({"items": rows}))

    def handle_panel_report(self, message):
        # one PDF with the dance teacher's own section - the same the staff room shows
        r = self._teacher().renderer
        self.progress.reload()
        name = (message.data or {}).get("name")
        names = [name] if name else self.progress.names()
        learners = [ln for ln in (self.progress.learner(n) for n in names) if ln]
        data = report.staffroom_pdf([{**ln, "sections": {self.teacher_id: self.section(ln)}}
                                     for ln in learners], r)
        file = "-".join(x for x in (r.line("subject"), learners[0]["name"] if name and learners else "") if x)
        self.bus.emit(message.response({"pdf": base64.b64encode(data).decode("ascii"), "file": file or "report"}))

    # -- while it runs -----------------------------------------------------------

    def _command(self, utterance):
        for name in CONTROLS:
            if self.voc_match(utterance or "", name):
                return name
        # "I need a break" - teacher-core's words for a pause, in every teacher
        try:
            if self._teacher().reader.said(utterance or "", "pause", core=True):
                return "pause"
        except Exception:  # noqa: BLE001 - no pause words in this language
            pass
        return None

    def _serious(self, utterances):
        """(kind, danger) when something serious is said in the middle of a
        dance - teacher-core's safety layer, the same in every teacher."""
        s = self.safety()
        for utterance in utterances:
            kind = s.heard(utterance or "")
            if kind:
                return kind, s.danger(utterance)
        return None

    def can_converse(self, message=None):
        if self._running is None or message is None:
            return False
        utterances = message.data.get("utterances") or []
        return bool(self._serious(utterances)) or any(self._command(u) for u in utterances)

    def converse(self, message=None):
        if self._running is None or message is None:
            return False
        utterances = message.data.get("utterances") or []
        serious = self._serious(utterances)
        if serious:
            self._safety_stop(*serious)
            return True
        for utterance in utterances:
            command = self._command(utterance)
            if command:
                self._do(command)
                return True
        return False

    def _safety_stop(self, kind, danger):
        """A child says something serious while dancing: the music and the
        dance stop at once, without "well danced" or a last chord, and the
        teacher answers the way every teacher does. Nothing is kept."""
        self._quiet_stop = True
        self._controls.stop()
        self._band_end(finish=False)
        with self._film_lock:
            self._film_id += 1
            self._film = None
        self.say_safety(kind, danger)

    def _do(self, command):
        texts = self._texts()
        if command == "mirror":
            self._mirror = not self._mirror
            self._redraw()
            self.speak(texts["say"]["mirror_on" if self._mirror else "mirror_off"])
        elif command == "feet":
            self._feet_only = not self._feet_only
            self._redraw()
        elif command == "again":
            self._controls.do_again()
        elif command in ("leader", "follower", "both"):
            self._part = command
            if self._dancer:
                self._dancer.part = command
            self._redraw()
            self.speak(texts["say"]["part_" + command])
        elif command == "slower":
            self._controls.go_slower()
        elif command == "pause":
            self._controls.pause()
        elif command == "resume":
            self._controls.resume()

    def can_stop(self, message):
        return self._running is not None

    def stop(self):
        if self._running is None:
            return super().stop()
        self._controls.stop()
        try:
            self.speak(self._texts()["say"]["stopped"])
        except Exception:
            pass
        return True
