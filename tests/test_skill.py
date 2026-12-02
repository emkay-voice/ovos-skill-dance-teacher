"""The skill on a fake bus: intents, the screen, music, converse and stop."""
import base64

from ovos_bus_client.message import Message


def utterance(text):
    return Message("test", {"utterance": text})


def _picture(skill):
    return base64.b64decode(skill.gui["image"].split(",", 1)[1]).decode("utf-8")


def test_teach_me_the_waltz(skill):
    steps, ended = [], []
    skill.bus.on("ovos.dance_teacher.step", lambda m: steps.append(m.data))
    skill.bus.on("ovos.dance_teacher.ended", lambda m: ended.append(m.data))
    skill.handle_dance(utterance("let's dance the waltz"))
    assert skill.said[0] == "Let's dance the waltz."
    assert "1, 2, 3" in skill.said and skill.said[-1] == "Well danced!"
    assert skill.pages == ["SYSTEM_ImageFrame"] and steps[0]["dance"] == "waltz"
    assert ended == [{"dance": "waltz"}] and skill.released == 1 and skill._running is None


def test_the_band_plays_the_dance(skill):
    asked = []

    def band(message):
        asked.append(message.data)
        skill.bus.emit(message.response({"ok": True, "bar_start": 0.0, "top_start": 0.0, "tempo": message.data["tempo"],
                                         "beats_per_bar": 4}))
    skill.bus.on("ovos.jamband.background.start", band)
    stops = []
    skill.bus.on("ovos.jamband.background.stop", lambda m: stops.append(m.data))
    skill.handle_dance(utterance("let's dance the cha-cha"))
    assert asked and asked[0]["style"] == "chacha" and asked[0]["steady"] and asked[0]["intro"] >= 2
    assert stops and stops[-1]["finish"]


def test_a_lesson_with_the_band_getting_faster(skill):
    asked, tempos = [], []

    def band(message):
        asked.append(message.data)
        skill.bus.emit(message.response({"ok": True, "bar_start": 0.0, "top_start": 0.0, "tempo": message.data["tempo"],
                                         "beats_per_bar": 3}))

    def tempo(message):
        tempos.append(message.data["tempo"])
        skill.bus.emit(message.response({"ok": True, "bar_start": 0.0, "change_start": 0.0, "change_bar": 0,
                                         "tempo": message.data["tempo"], "beats_per_bar": 3}))
    skill.bus.on("ovos.jamband.background.start", band)
    skill.bus.on("ovos.jamband.background.tempo", tempo)
    skill.handle_lesson(utterance("teach me the waltz"))
    assert "First watch: slowly, without music." in skill.said and skill.said[-1] == "Well danced!"
    assert asked[0]["tempo"] == 72 and tempos and tempos[-1] == 90 and tempos == sorted(tempos)


def test_which_dance(skill):
    skill.answers = ["salsa please"]
    skill.handle_lesson(utterance("teach me to dance"))
    assert skill.said[0].startswith("Which dance?") and skill.said[1] == "Let's dance salsa."


def test_the_frames_move_in_time(skill):
    skill._clock.t = 10.0
    skill._show({"dance": "waltz", "start": 10.0, "beat": 1.0})
    seen = {_picture(skill)}
    for _ in range(10):
        seconds, fn, args = skill.frames_due.pop(0)
        skill._clock.t += seconds
        fn(*args)
        seen.add(_picture(skill))
    assert len(seen) > 5


def test_mirror_and_feet_while_dancing(skill):
    skill._running = "waltz"
    skill._clock.t = 10.0
    skill._show({"dance": "waltz", "start": 10.0, "beat": 1.0})
    before = _picture(skill)
    assert skill.can_converse(Message("", {"utterances": ["mirror it"]}))
    skill.converse(Message("", {"utterances": ["mirror it"]}))
    assert _picture(skill) != before and skill.said[-1].startswith("Not mirrored")
    skill.converse(Message("", {"utterances": ["just the feet"]}))
    assert "<circle" not in _picture(skill)            # no figure (its head is a circle)
    assert not skill.can_converse(Message("", {"utterances": ["what's the weather"]}))
    skill._running = None


def test_stop(skill):
    assert not skill.stop()
    skill._running = "waltz"
    assert skill.stop() and skill._controls.stopped
    skill._running = None


def _ask(skill, msg_type, data=None):
    answers = []
    skill.bus.on(msg_type + ".response", lambda m: answers.append(m.data))
    skill.bus.emit(Message(msg_type, data or {}))
    return answers[-1]


def test_the_control_panel(skill):
    skill.initialize()
    items = _ask(skill, "ovos.dance_teacher.dances")["items"]
    from ovos_skill_dance_teacher.drawing import DANCES
    assert {i["id"] for i in items} == set(DANCES) >= {"waltz", "chacha", "swing", "salsa", "line_dance", "polka"}
    waltz = [i for i in items if i["id"] == "waltz"][0]
    assert waltz["name"] == "The waltz" and waltz["picture"] == "waltz.svg" and waltz["slow"] < waltz["tempo"]
    assert _ask(skill, "ovos.dance_teacher.lesson", {"id": "hula"})["error"] == "unknown dance"
    skill._running = "salsa"
    assert _ask(skill, "ovos.dance_teacher.start", {"id": "waltz"})["error"] == "busy"
    assert _ask(skill, "ovos.dance_teacher.stop")["stopped"]
    skill._running = None


def test_i_am_the_follower(skill):
    skill._running = "waltz"
    skill._clock.t = 10.0
    skill._show({"dance": "waltz", "start": 10.0, "beat": 1.0})
    assert "#ff5c9a" not in _picture(skill)
    skill.converse(Message("", {"utterances": ["i'm the follower"]}))
    assert "#ff5c9a" in _picture(skill) and skill.said[-1] == "The follower's part, in pink."
    skill.converse(Message("", {"utterances": ["show both"]}))
    assert skill._part == "both" and _picture(skill).count("#ff5c9a") > 3
    skill._running = None


def test_one_tour_of_the_lanciers(skill):
    ended = []
    skill.bus.on("ovos.dance_teacher.ended", lambda m: ended.append(m.data["dance"]))
    skill.handle_dance(utterance("let's dance the lanciers, second tour"))
    assert ended == ["lanciers_2"] and "Second tour – Les Lignes" in skill.said
