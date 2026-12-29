# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-dance-teacher/main/icon.png' card_color='#ff5c9a' width='50' height='50' style='vertical-align:bottom'/> Dance teacher

> **Not reviewed by professionals** – none of the texts have been read through
> by teachers or other professionals yet. Corrections are very welcome as an issue.

**Learn to dance at home, by voice, with steps on the screen and a band playing along.**

A dance teacher for [OpenVoiceOS](https://openvoiceos.org), made for [Emkay](https://emkay.ai) and working on
any OVOS. Emkay shows the steps – footprints that light up on the beat, and a dancing figure – counts the
way dance teachers count, and has [ovos-skill-jamband](https://github.com/emkay-voice/ovos-skill-jamband)
play the music, in the right style and tempo, on
[ovos-phal-plugin-midi](https://github.com/emkay-voice/ovos-phal-plugin-midi).

> Sixteen dances to learn and dance with Emkay – waltz, Viennese waltz (the turning box and
> the natural turns), foxtrot,
> quickstep, tango, cha-cha, rumba, swing, jive, salsa, bachata, polka, the two-step and two line dances
> of our own – and three
> dances in a set, square dance, the lanciers and contra dance, with Emkay as the caller – with footprints, the figure, the counts and the band, in lessons that start
> slow and get faster, the leader's and the follower's part. What comes next is tracked in the issues
> here and in ovos-skill-jamband.

```
"teach me the waltz"            a lesson: the box step slowly while Emkay tells how it goes, then
                                counted - "1, 2, 3 ... 4, 5, 6" - then with the band, a little faster
                                each time, and at last the whole dance at its real tempo
"let's dance the cha-cha"       just the dance, with the band: "2, 3, cha-cha-cha"
"teach me the line dance"       counted in: "5, 6, 7, 8"
"teach me square dance"         Emkay is the caller: "Bow to your partner ... allemande left your
                                corner ... promenade!" - a walk-through first, then with the band
"let's dance the lanciers"      the old ballroom quadrille, all five tours, called in your own
                                language - "the lanciers, first tour" for just one
"teach me contra dance"         two long lines, partners facing - called in English
"what dances do you know?"
"slower" / "again"              back a step / this part once more
"pause" / "continue"
"mirror it"                     your left on the left, like a teacher facing the class - or not
"just the feet"                 the footprints alone (say it again for the figure)
"I'm the follower"              the follower's steps, in pink - "I'm the leader", "both parts"
"stop"

"lær mig vals", "lad os danse cha-cha-cha", "lær mig squaredance", "lad os danse lanciers",
"lær mig lanciers første tur",
"langsommere", "spejlvend", "kun fødderne"   (Danish)
```

Emkay counts the first rounds of each part aloud, then lets you dance; the picture keeps counting. Without the jam band (or without a MIDI instrument) the dance is counted on the clock.

![Every dance's steps](https://raw.githubusercontent.com/emkay-voice/ovos-skill-dance-teacher/main/docs/steps.svg)

It is a sibling of [ovos-skill-exercise-coach](https://github.com/emkay-voice/ovos-skill-exercise-coach)
and is built the same way: the skill draws its pictures and sends them to the screen in time with the
count, the jam band plays background music over the bus and tells the skill its beat grid, and the MIDI
plugin plays it. Voice, sound and pictures, each in its own skill or plugin, talking over the bus.

## What you see

- **Footprints from above** – the floor seen from above with two feet. The foot that moves lights up on
  its beat, with an arrow to where it goes and the count next to it. This is how dance steps have always
  been drawn, and it is what makes a step easy to understand.
- **A dancing figure** beside them, in the coach's style: the weight shifting, knees, arms.
- **Mirrored**, like a teacher facing the class, so your right is on the right – or not, as you like.
- **Couples in two colours** – the leader and the follower, so you see who does what.
- **Formations from above** for square and contra dances: a dot for each dancer, arrows for where the
  couples go.

Pictures are SVG drawn by the skill and sent to the system image page as frames in time with the
count, as the exercise coach does it – so they move on every screen, also those that do not play SVG
animation (the Mark II's).

## What Emkay says

Dance counts, not just numbers:

- waltz: "one, two, three"
- foxtrot: "slow, slow, quick-quick"
- cha-cha: "two, three, cha-cha-cha"
- line dances: "five, six, seven, eight" to count in

For square dance and lanciers Emkay is **the caller**, calling the figures in time: "Honour your
partner … do-si-do … promenade!" A voice assistant is made for that job.

All of it in every Emkay language (those with at least 80 % of OVOS translated).

## How a lesson goes

1. Emkay shows the step slowly, without music, and tells what happens.
2. Then slowly, counted.
3. Then with the band, at the tempo to learn it at (`slow` in the dance file), counted twice round.
4. Then a little faster, twice, the band changing its tempo on a bar line – a bar to breathe, "a
   little faster", and on.
5. At last the whole dance at its real tempo, on your own, ending on the band's last chord.

You can say "slower" (back a step; with the band, the band a bit slower), "again" (this part once more),
"pause" and "continue", "just the feet", "mirror it", "stop". A waltz lesson takes a minute and a half
or so. When a dance has more figures than its basic step, they will be put together into a small
routine here.

## One of the teacher family

The dance teacher is one of Emkay's teachers on
[ovos-teacher-core](https://github.com/emkay-voice/ovos-teacher-core), and shares with them what isn't
about dancing. It still teaches its own way – the beat, the footprints, the figure and the band – so
there are no exercises and no "I show you, we do it together, you try".

- **The same learners as the other teachers.** "It's Sofie's turn" means Sofie here too. When someone
  is learning on the device, the dance teacher keeps which dances they have danced, the fastest tempo
  they danced each one at, whether they got all the way to the dance's own tempo, whether they went
  through a whole lesson, and which part they danced (leader, follower or both). Nobody is asked who
  it is before a dance – with no learner, nothing is kept. Nothing of what is said is kept.
- **The staff room.** That is the dance teacher's section in the shared overview of a learner, and in
  the "all teachers" PDF from the control panel: "The waltz", "leader · 84 of 90 bpm", with a bar for
  the tempo steps reached.
- **The safety layer.** If a child says something serious in the middle of a dance, the music and the
  dance stop at once and the teacher answers the calm way every teacher does – a grown-up to tell, the
  helpline said and shown. Nothing is kept. "I need a break" pauses the dance, as in every teacher.
- **Calm mode**, turned on per learner in the control panel, without any label or reason. The plan
  first ("First we watch. Then we count slowly. Then the band plays … Then we are done."), the
  watching slower and twice, the same words every time, a warning before the band starts, before it
  gets faster and before the last time round, no big last chord – and the lesson's parts as dots in the
  corner of the picture, filled in as you go.
- **The teacher pipeline and the catalogue.** "Teach me the tango", "shall we practise the jive?",
  "school time" – the pipeline knows every dance (`subject.voc`, `topic_<dance>.voc`), so Emkay can
  point to the dance teacher, offer to fetch it, and only load it when someone wants to dance.
- **Answers.** "What is a waltz?", "how is the cha-cha counted?" are answered with the dance's
  picture, before Wikipedia – and "Shall we practise it?" afterwards starts a lesson.
- **The control panel** has the shared learners list (PDFs, calm mode) and "answer questions" beside
  the dances and the dance settings.

## The dances

Now: the waltz box step, the cha-cha basic, the rumba box (slow, quick-quick), the swing six-count
basic, the jive basic, the salsa basic on 1, the bachata basic, the polka step (in 2/4), the tango walks and tango close (slow, slow,
quick-quick-slow), the country two-step (quick, quick, slow, slow), the social foxtrot (slow, slow, quick,
quick), the quickstep's walks and chassés (slow, slow, quick-quick-slow), and Emkay's line dance (a grapevine right and left, three steps forward and back – sixteen counts, our own,
not one that belongs to a song). The tango and the two-step travel across the floor: their file says how far a round goes
(`"travel": [0, 3.0]` – three foot lengths forward), and the floor follows the dancer, its boards
going by. So do the foxtrot and the quickstep.

Dances that turn say how far a round turns (`"wall_turn": 90`, a quarter to the right) – all at once
at the end of the round (Emkay's four-wall line dance, which faces a new wall each round) or all
through it (`"turning": "continuous"`: the Viennese waltz, first as the turning box, then its natural
turns – a whole turn every two bars). The feet are
drawn as you feel them, and a small compass shows where the screen – the wall you started facing – is
now.

**Dances in a set** – square dance, the lanciers and contra dance – are drawn as the set from above:
four couples in a square (or, for contra, `"formation": "longways"`: two long lines, partners facing –
and at the end of each round the couples pass and move on a place, the ends waiting out every other
round, so you dance with new neighbours), a dot for each dancer (leaders filled, followers rings, each couple its colour, you – couple
one, at the bottom – with a ring round you), arrows where they go, and a row of dots for the figures.
Their files (`"kind": "set"`) are a list of moves – `honour_partner`, `circle_left`, `allemande_left`,
`dosido`, `swing`, `promenade`, `heads_cross`, `ladies_center` and more, worked out in `drawing.py` –
each with its beats. Emkay calls each figure two beats before it. Square and contra dance are called in
English, as they are everywhere (also in the Danish squaredance clubs); the lanciers in your own language. The lanciers comes in its five tours, after the old dance books and
simplified so they can be shown and called: 1 Les Tiroirs (the head couples forward, turning their
opposites, crossing over and back, turning corners; then the sides), 2 Les Lignes (crossing, turning
partners, all forward and back), 3 Les Moulinets (the ladies' star and the gentlemen's star), 4 Les
Visites (visiting the couple to the right and to the left, crossing over and back), 5 Les Lanciers (the
grand chain, the march round the room, all forward and back, a circle, the grand chain home). A tour
starts with its name being called; a dance file marks it with `"tour": n` on its first move, and "first
tour" (in each language's words) dances just that one. A lesson is
a walk-through, slowly without music, then the dance with the band. Planned:

1. **Basic steps, couples and alone:** waltz (box step), foxtrot, cha-cha, salsa, swing / lindy, tango,
   rumba, polka.
2. **Line dance and country:** simple line dances and the two-step. Generic line dances of our own,
   rather than the well-known ones that belong to particular songs.
3. **Lanciers and contra dances:** the lanciers is a quadrille from the 1800s, still danced at Danish
   school balls and weddings; its figures are free, from old dance books.
4. **Square dance**, with Emkay as the caller.

The steps are written as data (one file per dance, like the coach's exercises and the jam band's
styles), so a dance is easy to add: `dances/<id>.json` has the jam band style and tempo (`tempo` the
dance's own, `slow` to learn it at), how many beats a round has, the hold of the arms, where the feet
start, and the steps:

```json
{"at": 0, "foot": "L", "to": [-0.4, 1.1], "count": "1"}
```

`at` is the beat in the round (`3.5` is the "and"; in a swing dance it is swung), `to` where the foot
goes, in foot lengths (x to your right, y forward), `count` what the picture shows, and
`"weight": false` for a touch that doesn't take the weight. In a couple dance the follower's part is
worked out from the leader's – the other foot, the other way, as in a closed hold – unless the file
writes it out (`follower_steps`); `"couple": false` for a dance danced alone, like the line dance. Each language's `dance.json` has the dance's
name, how it goes in a sentence or two, and its counts – the `calls` Emkay says on their beats.
`python tools/draw.py` draws the sheet above; the tests check that every round comes back where it
started and that the feet never land on each other.

## The bus

- `ovos.dance_teacher.step` `{dance, running}` when the picture changes to another dance or pose,
  `ovos.dance_teacher.ended` `{dance}` at the end.
- The music: `ovos.jamband.background.start` with the dance's style, its slow tempo, an intro of at
  least two bars and `steady` (not turned down while Emkay counts); the dance starts on the band's
  `top_start`, counted in `beats_per_bar`; `ovos.jamband.background.tempo` makes it faster in a
  lesson, and the next part starts on the bar the new tempo begins on. Needs ovos-skill-jamband
  0.3.0 or newer.

## The control panel's page

The dance teacher's page in [ovos-control-panel](https://github.com/OpenVoiceOS/ovos-control-panel)
(`controlpanel.json`) lists every dance with its picture, how it goes and its tempos, with a button for
a lesson and one for just the dance on the device, a stop button, and the settings.

## Settings

On the dance teacher's page in the control panel, or in the file below.

For the control panel (each answered with `.response`): `ovos.dance_teacher.dances`,
`ovos.dance_teacher.lesson` `{id}`, `ovos.dance_teacher.start` `{id}` and `ovos.dance_teacher.stop`.

The questions are answered without the wake word – the listener's hybrid mode, through
[ovos-patient-listening](https://github.com/emkay-voice/ovos-patient-listening) – but never while the
music plays; then the wake word is the way in.

## Without the control panel

The settings are in `~/.config/mycroft/skills/ovos-skill-dance-teacher.emkay-voice/settings.json`:

| Setting | Default | What it does |
|---|---|---|
| `answer_questions` | `true` | Answer questions about dancing when they're asked of the assistant, before Wikipedia, and offer a lesson |
| `music` | `true` | The [jam band](https://github.com/emkay-voice/ovos-skill-jamband) plays in the dance's style. Without it, Emkay counts on its own |
| `music_volume` | `40` | How loud the music is, 10–100 |
| `count_aloud` | `true` | Count aloud |
| `part` | `"leader"` | In couple dances: the steps of the `"leader"`, the `"follower"` or `"both"` side by side |
| `mirror` | `true` | Mirrored, like a teacher facing you: your left foot on the left of the screen |
| `voice_ahead` | `0.15` | Say each count this many seconds early, for a voice that takes a moment to start, 0–1.5 |
| `answer_seconds` | `30` | How long it waits for an answer before a kind reminder, 10–300 seconds |
| `break_seconds` | `600` | After "I need a break": how long it listens for "ready" before it wants the wake word |
| `calm` | not set | `true` gives half as long again to answer. Not set, it follows the learner in [ovos-teacher-core](https://github.com/emkay-voice/ovos-teacher-core), if you have it |

For example, the follower's steps, and louder music:

```json
{
  "part": "follower",
  "music_volume": 60
}
```

OpenVoiceOS makes the file the first time the skill runs: add your lines inside its `{ }` and keep
the rest. Changes work from the next dance.

## What the jam band needs

Done in ovos-skill-jamband 0.3.0: time signatures (3/4, 2/4) with `beats_per_bar` in the beat
grid, the new styles, and tempo changes while it plays. As it was planned:

The jam band played in 4/4, and the coach asks for its background music
with `ovos.jamband.background.start` (style, tempo, parts, tune, intro, steady) and gets the beat grid
back. For dancing it needs a bit more – and every bit of it makes the jam band better on its own too:

- **Time signatures:** 3/4 for the waltz, 2/4 for the polka (and the march), with `beats_per_bar` in
  the beat grid it answers with, so a skill counts "one, two, three".
- **New styles:** waltz, Viennese waltz, polka, cha-cha, salsa, rumba, country / two-step and quadrille
  (lanciers) – tango and swing are there already.
- **A tempo per dance and tempo changes while it plays:** from a slow waltz at about 90 to a quickstep,
  and a little faster each time round while you practise (`ovos.jamband.background.tempo`, from the
  next bar, with the new grid in the answer).
- Tunes that fit: the library's tunes in 3/4 too (waltzes), and the dance teacher's own themes, which it
  brings along as the coach does (`own`).

## What it will not do

It does not watch you. There is no camera: Emkay shows and counts, nothing looks at you – "nobody
listening in" holds for watching too.

## Development

```bash
pip install -e ".[test]"
pytest -q tests
python tools/draw.py            # docs/steps.svg
```

`drawing.py` draws the pictures from the step data (pure Python, it runs in Emkay's browser too),
`teacher.py` gives a lesson or dances a dance on the clock (nothing in it knows about OVOS), `learning.py`
keeps how far a learner came and writes the staff room's section, `__init__.py` is the skill, on
ovos-teacher-core's `TeacherSkill`. The dances are teacher-core topics without engines (`make_topics`), so
the pipeline, the catalogue and school time know them. The control panel's page is built from
`controlpanel.teacher.json` with `python -m ovos_teacher_core.controlpanel .`.

## Plan

1. ~~Footprints and the figure, drawn from step data in time with the count.~~
2. ~~The first basic steps (waltz, cha-cha, swing, salsa, a simple line dance) – with 3/4 in the jam band.~~
3. ~~Lessons: slow without music, counted, with music, up to tempo.~~
4. More dances and styles; ~~couples with the leader and the follower~~ (done: the leader in yellow,
   the follower in pink, side by side or one part alone; a setting and "I'm the follower").
5. Lanciers, contra and square dance, with formations from above and Emkay as the caller.
6. ~~One of the teacher family on ovos-teacher-core: learners, the staff room, safety, calm mode, the
   pipeline and answers (#11).~~

## Questions and ideas

Ask, share an idea or show what you made in [Teachers](https://github.com/orgs/emkay-voice/discussions/categories/teachers) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-dance-teacher/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
