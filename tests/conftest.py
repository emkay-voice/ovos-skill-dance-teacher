"""Shared fixtures. The package is installed (pip install -e .), so it is
imported as ovos_skill_dance_teacher."""
import itertools
import json
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

_TMP = tempfile.mkdtemp(prefix="dance-teacher-tests-")
os.environ["XDG_CONFIG_HOME"] = os.path.join(_TMP, "config")
os.environ["XDG_DATA_HOME"] = os.path.join(_TMP, "data")

import pytest  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
#: Emkay's languages (emkay-voice/design's languages.json) have every text. Other
#: languages come one file at a time from OVOS Localize, so they may be partial.
LANGS = ["ca-ES", "da-DK", "de-DE", "en-US", "es-ES", "eu-ES", "fr-FR", "gl-ES", "it-IT", "nb-NO", "nl-NL",
         "pt-BR", "pt-PT", "sv-SE"]
_ids = itertools.count(1)


class FakeClock:
    """A clock that moves only when the teacher waits, so tests run at once."""

    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


@pytest.fixture
def texts():
    return {lang: json.loads((ROOT / "locale" / lang / "dance.json").read_text(encoding="utf-8")) for lang in LANGS}


@pytest.fixture
def skill():
    from ovos_utils.fakebus import FakeBus
    from ovos_skill_dance_teacher import DanceTeacherSkill
    from ovos_skill_dance_teacher import teacher as teacher_module
    DanceTeacherSkill.__del__ = lambda self: None
    s = DanceTeacherSkill(bus=FakeBus(), skill_id=f"ovos-skill-dance-teacher.test{next(_ids)}")
    s.said, s.answers, s.pages, s.released = [], [], [], 0
    s.speak = lambda text, *a, **k: s.said.append(text)
    s.get_response = lambda *a, **k: s.answers.pop(0) if s.answers else None
    s.gui.show_page = lambda page, **k: s.pages.append(page)
    teacher_module.random.choice = lambda options: options[0]
    s.frames_due = []
    s._later = lambda seconds, fn, *args: s.frames_due.append((seconds, fn, args))

    def release():
        s.released += 1
    s.gui.release = release
    clock = FakeClock()
    s._clock = clock
    original = teacher_module.Controls.wait

    def wait(self, seconds):
        clock.t += max(seconds, 0.01)
        woken = self.wake.is_set()
        self.wake.clear()
        return woken
    teacher_module.Controls.wait = wait
    yield s
    teacher_module.Controls.wait = original
    s.shutdown()
