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
"""
import base64
import threading
import time

from ovos_bus_client.message import Message
from ovos_patient_listening import PatientListening
from ovos_utils import classproperty
from ovos_utils.process_utils import RuntimeRequirements
from ovos_workshop.decorators import intent_handler

try:
    from ovos_workshop.skills.converse import ConversationalSkill
except ImportError:                                  # older ovos-workshop
    from ovos_workshop.skills import OVOSSkill as ConversationalSkill

from .drawing import DANCES, TOURS, dance_by_id, frame, set_calls
from .teacher import Controls, Stopped, Teacher, find_dance, find_tour, join_list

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


class DanceTeacherSkill(PatientListening, ConversationalSkill):
    answer_seconds = 30            # quiet seconds before a reminder (ovos-patient-listening)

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
        self._teacher = None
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

    def initialize(self):
        for msg_type, handler in (("dances", self.handle_panel_dances),
                                  ("lesson", self.handle_panel_lesson),
                                  ("start", self.handle_panel_start),
                                  ("stop", self.handle_panel_stop)):
            self.add_event(BUS + msg_type, handler)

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
                        part=self._part)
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
        if self._gui_shown:
            self._gui_shown = False
            self._last_frame = None
            self.gui.release()

    # -- speech --------------------------------------------------------------

    def _say(self, text, wait=True):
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
        self._mirror = self._flag("mirror")
        self._feet_only = False
        part = str(self._setting("part")).lower()
        self._part = part if part in ("leader", "follower", "both") else "leader"
        try:
            voice_ahead = max(0.0, min(1.5, float(self._setting("voice_ahead"))))
        except (TypeError, ValueError):
            voice_ahead = DEFAULTS["voice_ahead"]
        self._teacher = Teacher(texts, {**DANCES, **TOURS}, say=self._say, show=self._show, controls=self._controls,
                                clock=self._clock, music=_Band(self),
                                count_aloud=self._flag("count_aloud"), voice_ahead=voice_ahead)
        self._teacher.part = self._part
        self._teacher.set_calls = set_calls
        completed = False
        try:
            (self._teacher.lesson if lesson else self._teacher.run)(dance_id)
            completed = True
        except Stopped:
            pass
        finally:
            self._band_end(finish=completed)
            self._end_screen(dance_id)
            with self._lock:
                self._running = None
                self._teacher = None

    def _names(self, texts, ids):
        return [texts["dances"][i]["name"] for i in ids]

    @intent_handler("lesson.intent")
    def handle_lesson(self, message):
        self._from(message, lesson=True)

    @intent_handler("dance.intent")
    def handle_dance(self, message):
        self._from(message, lesson=False)

    def _from(self, message, lesson):
        texts = self._texts()
        dance_id = find_dance(message.data.get("utterance", ""), texts)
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

    # -- while it runs -----------------------------------------------------------

    def _command(self, utterance):
        for name in CONTROLS:
            if self.voc_match(utterance or "", name):
                return name
        return None

    def can_converse(self, message=None):
        if self._running is None or message is None:
            return False
        return any(self._command(u) for u in message.data.get("utterances") or [])

    def converse(self, message=None):
        if self._running is None or message is None:
            return False
        for utterance in message.data.get("utterances") or []:
            command = self._command(utterance)
            if command:
                self._do(command)
                return True
        return False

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
            if self._teacher:
                self._teacher.part = command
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
            return False
        self._controls.stop()
        try:
            self.speak(self._texts()["say"]["stopped"])
        except Exception:
            pass
        return True
