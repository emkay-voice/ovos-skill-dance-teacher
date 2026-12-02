# ovos-skill-dance-teacher

**Learn to dance at home, by voice, with steps on the screen and a band playing along.**

A dance teacher for [OpenVoiceOS](https://openvoiceos.org), made for [Emkay](https://emkay.ai) and working on
any OVOS. Emkay shows the steps – footprints that light up on the beat, and a dancing figure – counts the
way dance teachers count, and has [ovos-skill-jamband](https://github.com/emkay-voice/ovos-skill-jamband)
play the music, in the right style and tempo, on
[ovos-phal-plugin-midi](https://github.com/emkay-voice/ovos-phal-plugin-midi).

> **Status: an idea being planned.** Nothing to install yet. This README describes what it is meant to be;
> the work is tracked in the issues here and in ovos-skill-jamband.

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
3. Then with music, at a slow tempo.
4. Then a little faster each time, up to the dance's real tempo.

You can say "slower", "again", "just the feet", "mirror it", "pause", "stop". At the end the steps are
put together into a small routine.

## The dances

1. **Basic steps, couples and alone:** waltz (box step), foxtrot, cha-cha, salsa, swing / lindy, tango,
   rumba, polka.
2. **Line dance and country:** simple line dances and the two-step. Generic line dances of our own,
   rather than the well-known ones that belong to particular songs.
3. **Lanciers and contra dances:** the lanciers is a quadrille from the 1800s, still danced at Danish
   school balls and weddings; its figures are free, from old dance books.
4. **Square dance**, with Emkay as the caller.

The steps are written as data (one file per dance, like the coach's exercises and the jam band's
styles), so a dance is easy to add.

## What the jam band needs

The jam band plays in 4/4 today, at a tempo per style, and the coach asks for its background music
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

## Plan

1. Footprints and the figure, drawn from step data in time with the count.
2. The first basic steps (waltz, cha-cha, swing, salsa, a simple line dance) – with 3/4 in the jam band.
3. Lessons: slow without music, counted, with music, up to tempo.
4. More dances and styles; couples with the leader and the follower.
5. Lanciers, contra and square dance, with formations from above and Emkay as the caller.

## License

Apache-2.0, like the rest of emkay-voice. Made for [Emkay](https://emkay.ai) by emkay-voice; maintained
by Andreas Lorensen.
