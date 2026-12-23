"""The dance teacher in the teacher family (ovos-teacher-core): the shared
learners and the staff room, the safety layer, calm mode, the teacher
pipeline, answers - and that it still teaches its own way."""
import base64
import json

import pytest
from ovos_bus_client.message import Message

from ovos_skill_dance_teacher import learning
from ovos_skill_dance_teacher.drawing import DANCES
from ovos_teacher_core.progress import Progress

from conftest import LANGS, ROOT


def utterance(text, **data):
    return Message("test", {"utterance": text, **data})


@pytest.fixture
def learners(skill, tmp_path):
    """A learners file of its own, with Sofie learning on the device."""
    path = str(tmp_path / "learners.json")
    skill.progress = learning.DanceProgress(path, owner="dance")
    skill.progress.add("Sofie", "g3")
    skill.progress.save()
    return path


@pytest.fixture
def spoken(skill):
    """What teacher-core says (it speaks on the bus, not through speak())."""
    out = []
    skill.bus.on("speak", lambda m: out.append(m.data["utterance"]))
    return out


def _band(skill, beats=3):
    stops = []

    def start(message):
        skill.bus.emit(message.response({"ok": True, "bar_start": 0.0, "top_start": 0.0,
                                         "tempo": message.data["tempo"], "beats_per_bar": beats}))

    def tempo(message):
        skill.bus.emit(message.response({"ok": True, "bar_start": 0.0, "change_start": 0.0,
                                         "tempo": message.data["tempo"], "beats_per_bar": beats}))
    skill.bus.on("ovos.jamband.background.start", start)
    skill.bus.on("ovos.jamband.background.tempo", tempo)
    skill.bus.on("ovos.jamband.background.stop", lambda m: stops.append(m.data))
    return stops


# -- what teacher-core knows of it ------------------------------------------------

def test_every_dance_is_a_topic_the_pipeline_hears(skill):
    a = skill.announcement()
    assert a["teacher_id"] == "dance" and set(a["grades"]) == set(DANCES)
    for lang in LANGS:
        assert a["langs"][lang]["subject"], lang
        assert set(a["langs"][lang]["topics"]) == set(DANCES), lang
    assert "waltz" in a["langs"]["en-US"]["topics"]["waltz"]
    assert "vals" in a["langs"]["da-DK"]["topics"]["waltz"]


def test_the_texts_are_there_in_every_language(texts):
    calm = {k for k in texts["en-US"]["say"] if k.startswith("calm_")}
    for lang in LANGS:
        assert calm <= set(texts[lang]["say"]), lang
        teacher = json.loads((ROOT / "locale" / lang / "teacher.json").read_text(encoding="utf-8"))
        for key in ("subject", "qa_what", "qa_what_3", "qa_what_set", "qa_counted", "qa_counted_set",
                    "staff_note", "staff_note_part", "staff_box_danced", "staff_box_full", "staff_step",
                    "staff_tried", "staff_part_leader", "staff_part_follower", "staff_part_both"):
            assert teacher.get(key), (lang, key)
        for dance_id in DANCES:
            assert teacher[f"topic_{dance_id}"] == [texts[lang]["dances"][dance_id]["name"]]
            assert (ROOT / "locale" / lang / f"topic_{dance_id}.voc").read_text(encoding="utf-8").strip()
        for voc in ("subject", "counted"):
            assert (ROOT / "locale" / lang / f"{voc}.voc").read_text(encoding="utf-8").strip(), (lang, voc)


def test_the_golden_utterances_still_have_their_intents(skill):
    from ovos_utils.fakebus import FakeBus
    from ovos_skill_dance_teacher import DanceTeacherSkill
    seen = []
    bus = FakeBus()
    bus.on("padatious:register_intent", lambda m: seen.append(m.data["name"].split(":")[-1]))
    s = DanceTeacherSkill(bus=bus, skill_id="ovos-skill-dance-teacher.golden")
    try:
        labels = set()
        for path in (ROOT / "test" / "end2end").glob("golden_utterances_*.jsonl"):
            labels |= {json.loads(line)["intent_label"] for line in path.read_text(encoding="utf-8").splitlines()
                       if line.strip()}
        assert labels and labels <= set(seen)
    finally:
        s.shutdown()


# -- the shared learners and the staff room ------------------------------------------

def test_how_far_sofie_came_is_kept_in_the_shared_file(skill, learners):
    _band(skill)
    skill.handle_lesson(utterance("teach me the waltz"))
    data = json.load(open(learners, encoding="utf-8"))
    waltz = data["learners"]["sofie"]["teachers"]["dance"]["waltz"]
    assert waltz["tempo"] == DANCES["waltz"]["tempo"] and waltz["full"] and waltz["danced"] == 1
    assert waltz["part"] == "leader" and waltz["lesson_at"]
    section = data["learners"]["sofie"]["sections"]["dance"]
    assert section["title"] == "Dance" and section["mastered"] == 1
    assert section["topics"][0]["title"] == "The waltz" and section["topics"][0]["full"]
    assert section["topics"][0]["note"] == "leader · 90 of 90 bpm" and section["step_label"] == "Tempo"
    assert section["boxes"] == [{"value": 1, "label": "times danced"}, {"value": 1, "label": "danced at full tempo"}]
    assert section["covered"] == ["The waltz"]


def test_stopped_on_the_way_keeps_the_tempo_reached(skill, learners):
    _band(skill)
    said = []

    def say(text, wait=True):
        said.append(text)
        if text.startswith("A little faster") or text.startswith("And a bit faster") or text.startswith("Faster now"):
            skill._controls.stop()
    skill._say_line = say
    skill.handle_lesson(utterance("teach me the waltz"))
    waltz = json.load(open(learners, encoding="utf-8"))["learners"]["sofie"]["teachers"]["dance"]["waltz"]
    assert waltz["tempo"] == DANCES["waltz"]["slow"] and not waltz["full"] and "lesson_at" not in waltz


def test_nobody_is_asked_who_it_is_and_nothing_is_kept_without_a_learner(skill, tmp_path):
    path = str(tmp_path / "learners.json")
    skill.progress = learning.DanceProgress(path, owner="dance")
    skill.handle_dance(utterance("let's dance the polka"))
    assert skill.said[-1] == "Well danced!" and not (tmp_path / "learners.json").exists()


def test_the_other_teachers_parts_are_left_alone(skill, learners):
    math = Progress(learners, owner="math")
    math.reload()
    math.record(math.learner("Sofie"), "math", "times_tables", "t1", "right")
    math.save()
    skill.handle_dance(utterance("let's dance the polka"))
    sofie = json.load(open(learners, encoding="utf-8"))["learners"]["sofie"]
    assert set(sofie["teachers"]) == {"math", "dance"} and sofie["teachers"]["math"]["times_tables"]["levels"]
    assert skill.progress.due(sofie, "dance") == [] and skill.progress.due(sofie, "math") == []


def test_the_staff_room_pdf_has_the_dance_teachers_section(skill, learners):
    skill.handle_dance(utterance("let's dance the polka"))
    answers = []
    skill.bus.on("ovos.dance_teacher.staffroom.response", lambda m: answers.append(m.data))
    skill.bus.emit(Message("ovos.dance_teacher.staffroom", {"name": "Sofie"}))
    assert base64.b64decode(answers[-1]["pdf"]).startswith(b"%PDF")
    sofie = json.load(open(learners, encoding="utf-8"))["learners"]["sofie"]
    assert sofie["sections"]["dance"]["topics"][0]["title"] == "The polka"
    assert sofie["sections"]["dance"]["topics"][0]["note"] == "leader · 120 of 120 bpm"
    rows = []
    skill.bus.on("ovos.dance_teacher.learners.response", lambda m: rows.append(m.data))
    skill.bus.emit(Message("ovos.dance_teacher.learners"))
    assert rows[-1]["items"][0]["name"] == "Sofie" and "the polka" in rows[-1]["items"][0]["topics"]
    assert len(rows) == 1           # one answer: teacher-core hears the page's prefix, nobody twice


def test_school_time_picks_the_dance_begun(skill, learners):
    sofie = skill.progress.learner()
    skill.progress.danced(sofie, "salsa", 70, DANCES["salsa"]["tempo"], "leader", True, False)
    skill.handle_lesson(utterance("", topic=""))
    assert skill.said[0] == "Let's dance salsa."


# -- calm mode ---------------------------------------------------------------------

def test_a_calm_lesson(skill, learners):
    skill.progress.set_calm(skill.progress.learner(), True)
    skill.progress.save()
    stops = _band(skill)
    motions = []
    show = skill._show
    skill._show = lambda m: (motions.append(m), show(m))
    skill.handle_lesson(utterance("teach me the waltz"))
    said = skill.said
    assert said[0] == "Let's dance the waltz."
    assert said[1].startswith("First we watch. Then we count slowly.")
    assert "Now the band starts playing. Still slowly." in said
    assert said.count("Now a little faster. The music gets a little faster.") == 2
    assert "Last time round. Then the music stops." in said
    assert said[-1] == "Well danced!"
    assert stops and not stops[-1]["finish"]                 # no big last chord
    plans = [m["plan"] for m in motions if "plan" in m]
    assert plans and plans[0][1] == 0 and plans[-1][1] == plans[-1][0]
    from ovos_skill_dance_teacher.drawing import frame
    assert frame("waltz", 0, plan=(6, 2)).count("<circle") == frame("waltz", 0).count("<circle") + 6


def test_calm_says_the_warning_before_the_band_gets_faster(skill, learners):
    skill.progress.set_calm(skill.progress.learner(), True)
    skill.progress.save()
    order = []
    _band(skill)
    skill.bus.on("ovos.jamband.background.tempo", lambda m: order.append(("tempo", m.data["tempo"])))
    skill._say_line = lambda text, wait=True: order.append(("say", text))
    skill.handle_lesson(utterance("teach me the waltz"))
    first_change = next(i for i, x in enumerate(order) if x[0] == "tempo")
    assert order[first_change - 1] == ("say", "Now a little faster. The music gets a little faster.")


def test_without_calm_mode_nothing_changes(skill, learners):
    stops = _band(skill)
    skill.handle_lesson(utterance("teach me the waltz"))
    assert not any(s.startswith("First we watch") for s in skill.said)
    assert stops[-1]["finish"]


# -- the safety layer --------------------------------------------------------------

def test_something_serious_in_the_middle_of_a_dance(skill, learners, spoken):
    skill._running = "waltz"
    heard = Message("", {"utterances": ["someone at home hits me"]})
    assert skill.can_converse(heard)
    assert skill.converse(heard)
    assert skill._controls.stopped and skill._quiet_stop
    assert spoken and any("not your fault" in s.lower() or "grown-up" in s.lower() for s in spoken)
    assert "Okay, we'll stop dancing." not in skill.said
    skill._running = None


def test_a_dance_stopped_by_the_safety_layer_keeps_nothing(skill, learners, spoken):
    _band(skill)

    def say(text, wait=True):
        skill.said.append(text)
        if text == "Ready, and":
            skill.converse(Message("", {"utterances": ["someone at home hits me"]}))
    skill._say_line = say
    skill.handle_dance(utterance("let's dance the polka"))
    assert "Well danced!" not in skill.said and skill.released == 0
    sofie = json.load(open(learners, encoding="utf-8"))["learners"]["sofie"]
    assert "dance" not in sofie.get("teachers", {})


def test_i_need_a_break_pauses_the_dance(skill):
    skill._running = "waltz"
    skill.converse(Message("", {"utterances": ["i need a break"]}))
    assert skill._controls.paused
    skill._running = None


# -- answers ---------------------------------------------------------------------------

def test_what_is_a_waltz(skill):
    a = skill.answer_question("what is a waltz")
    assert a.title == "The waltz" and a.conf >= 0.85
    assert a.offer == "qa_offer_lesson" and a.then == "lesson" and a.offer_data["eid"] == "waltz"
    assert a.lines[0][0] == "You dance the waltz in threes – one, two, three – at about 90 beats a minute."
    assert a.lines[1][0].startswith("The box step")
    assert a.drawing["kind"] == "svg" and a.drawing["svg"].startswith("<svg")


def test_how_is_the_cha_cha_counted(skill):
    a = skill.answer_question("how is the cha-cha counted")
    assert a.lines == [("You count the cha-cha like this: 2, 3 – cha-cha-cha – 2, 3 – cha-cha-cha.",) * 2]


def test_a_square_dance_is_called(skill):
    a = skill.answer_question("what is a square dance")
    assert "caller" in a.lines[0][0]


def test_no_answer_without_a_question_or_a_dance(skill):
    assert skill.answer_question("let's dance the waltz") is None
    assert skill.answer_question("what is the weather") is None


def test_yes_to_a_lesson_after_the_answer(skill):
    data = skill.prepared(skill.answer_question("what is a polka")).to_data()
    assert data["offer"] == "qa_offer_lesson" and data["then"] == "lesson"
    skill.after_answer(data)
    assert skill.said[0] == "Let's dance the polka." and "First watch: slowly, without music." in skill.said


# -- the teacher pipeline --------------------------------------------------------------

def test_the_pipelines_lesson(skill):
    skill.handle_teacher_request(Message("ovos.teacher.dance.request",
                                         {"mode": "lesson", "topic": "tango", "utterance": "teach me tango"}))
    assert skill.said[0] == "Let's dance the tango." and "First watch: slowly, without music." in skill.said


def test_the_pipelines_quick_practice_just_dances(skill):
    skill.handle_teacher_request(Message("ovos.teacher.dance.request",
                                         {"mode": "quick", "topic": "jive", "utterance": "shall we practise jive"}))
    assert skill.said[0] == "Let's dance the jive." and "First watch: slowly, without music." not in skill.said


def test_the_catalogue_reads_it(skill):
    from ovos_teacher_core.catalog import read_teacher
    t = read_teacher(str(ROOT))
    assert t["teacher_id"] == "dance" and not t["guarded"]
    assert "waltz" in t["langs"]["en-US"]["topics"] and t["langs"]["da-DK"]["subject"]


def test_the_control_panel_has_the_shared_learners(texts):
    page = json.loads((ROOT / "controlpanel.json").read_text(encoding="utf-8"))
    learners = [b for b in page["blocks"] if b.get("query") == "ovos.dance_teacher.learners"][0]
    sends = {a.get("send") or a.get("download") for a in learners["actions"]}
    assert sends == {"ovos.dance_teacher.report", "ovos.dance_teacher.staffroom", "ovos.dance_teacher.calm",
                     "ovos.dance_teacher.faces"}
    fields = {f["name"] for b in page["blocks"] if b["type"] == "form" for f in b["fields"]}
    assert "answer_questions" in fields and "practice_count" not in fields
    for lang in LANGS:
        words = json.loads((ROOT / "locale" / lang / "controlpanel.json").read_text(encoding="utf-8"))
        assert {"teacher.learners", "teacher.calm", "teacher.staffroom", "teacher.answer_questions",
                "dance.answer_questions.hint"} <= set(words)


def test_the_page_only_sends_its_own_messages():
    """The control panel refuses a page whose messages don't start with its own prefix."""
    page = json.loads((ROOT / "controlpanel.json").read_text(encoding="utf-8"))
    sent = set()

    def walk(o):
        if isinstance(o, dict):
            sent.update(v for k, v in o.items() if k in ("query", "send", "download"))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(page)
    assert sent and all(m.startswith(page["bus"]) for m in sent), sent


def test_the_page_is_built_from_controlpanel_teacher_json():
    from ovos_teacher_core import controlpanel
    page, _ = controlpanel.build(str(ROOT))
    assert page == json.loads((ROOT / "controlpanel.json").read_text(encoding="utf-8"))
