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

"""What the dance teacher keeps about a learner, in ovos-teacher-core's
shared learners file - the same learners as every other teacher - and its
section in the staff room.

Per dance, under ``teachers.dance``::

    "waltz": {"tempo": 84, "full": false, "danced": 3, "part": "leader",
              "lesson_at": 1765000000, "last_seen": 1765090000}

``tempo``: the fastest tempo danced all the way through, to the band or the
count; ``full``: at the dance's own tempo; ``danced``: how many times;
``part``: the part danced last time (couple dances); ``lesson_at``: when a
whole lesson was gone through. Nothing is kept of what was said.
"""
import time
from typing import List, Optional, Tuple

from ovos_teacher_core.progress import Progress

TEACHER_ID = "dance"
WEEK = 7 * 24 * 3600


class DanceProgress(Progress):
    """The shared learners file, with the dance teacher's own part in its own shape.
    Other teachers' parts (school time asks what is due for each) are read
    the usual way."""

    def state(self, learner: dict, teacher: str, engine: str) -> dict:
        if teacher != TEACHER_ID:
            return super().state(learner, teacher, engine)
        return learner.setdefault("teachers", {}).setdefault(teacher, {}).setdefault(engine, {})

    def due(self, learner, teacher, now: Optional[float] = None) -> List[Tuple[str, str]]:
        if teacher != TEACHER_ID:
            return super().due(learner, teacher, now)
        return []                      # a dance is never "due" - it is danced when it's wanted

    def tried(self, learner, teacher, engine) -> int:
        if teacher != TEACHER_ID:
            return super().tried(learner, teacher, engine)
        return int(learner.get("teachers", {}).get(teacher, {}).get(engine, {}).get("danced", 0))

    def danced(self, learner: dict, dance_id: str, tempo: int, full_tempo: int, part: str,
               lesson: bool, completed: bool, now: Optional[float] = None):
        """A dance (or a lesson) is over - stopped on the way or not. Nothing is
        kept when not a single part was danced."""
        if not tempo:
            return
        now = int(now or time.time())
        st = self.state(learner, TEACHER_ID, dance_id)
        st["tempo"] = max(int(st.get("tempo", 0)), int(tempo))
        st["full"] = bool(st.get("full")) or st["tempo"] >= int(full_tempo)
        st["danced"] = int(st.get("danced", 0)) + 1
        st["part"] = part
        if lesson and completed:
            st["lesson_at"] = now
        st["last_seen"] = now


def mine(learner: Optional[dict]) -> dict:
    return ((learner or {}).get("teachers") or {}).get(TEACHER_ID) or {}


def next_dance(learner: Optional[dict], dances: dict) -> str:
    """School time, or a lesson with no dance named: the one begun and not yet
    danced at its own tempo, else the first not danced at all, else the first."""
    done = mine(learner)
    ids = list(dances)
    begun = [d for d in ids if d in done and not done[d].get("full")]
    fresh = [d for d in ids if d not in done]
    return (begun or fresh or ids)[0]


def section(learner: dict, dances: dict, texts: dict, line, title: str, now: Optional[float] = None) -> dict:
    """The staff room's section (ovos-teacher-core docs/staffroom.md): which
    dances, at which tempo, in which part. A topic's bar is the dance's tempo
    steps reached - the tempo to learn it at up to its own - and its note
    says the tempo and the part: "leader · 84 of 90 bpm"."""
    from .teacher import lesson_plan, DANCED
    now = now or time.time()
    done = mine(learner)
    topics, strong, week, covered = [], [], [], []
    for dance_id, dance in dances.items():
        st = done.get(dance_id)
        if not st:
            continue
        words = texts["dances"][dance_id]
        name = words["name"][:1].upper() + words["name"][1:]
        tempi = [t for kind, t, *_ in lesson_plan(dance) if kind in DANCED]
        reached = int(st.get("tempo", 0))
        step = sum(1 for t in tempi if reached >= t) if not st.get("full") else len(tempi)
        data = {"tempo": reached, "full_tempo": int(dance["tempo"])}
        key = "staff_note"
        if dance.get("follower") and st.get("part") in ("leader", "follower", "both"):
            data["part"] = line(f"staff_part_{st['part']}")
            key = "staff_note_part"
        topics.append({"title": name, "note": line(key, data), "step": step, "steps": len(tempi) or 1,
                       "tried": int(st.get("danced", 0)), "pct": None, "due": False,
                       "full": bool(st.get("full")), "last_seen": st.get("last_seen")})
        if st.get("full"):
            strong.append(name)
        if st.get("lesson_at"):
            covered.append(name)
        if st.get("last_seen") and now - st["last_seen"] < WEEK:
            week.append(name)
    tried = sum(t["tried"] for t in topics)
    return {"teacher": TEACHER_ID, "title": title, "made": int(now), "grade": learner.get("grade"),
            "mastered": len(strong), "tried": tried, "pct": None,
            "boxes": [{"value": tried, "label": line("staff_box_danced")},
                      {"value": len(strong), "label": line("staff_box_full")}],
            "step_label": line("staff_step"), "tried_label": line("staff_tried"),
            "strong": strong, "this_week": week, "covered": covered, "topics": topics}
