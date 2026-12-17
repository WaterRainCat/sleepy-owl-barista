# Idea — Sleepy Owl Barista

## The frozen moment

First shift, first latte. The owl is concentrating with everything it has —
one wide eye locked on the pour, a sweat drop, beak slightly open — while
the other eye never quite woke up and Z's still drift off its ruffled head.
All that earnest effort produces a foam heart that is gloriously wrong:
tilted, one lobe ballooned, the other barely a bump, tip bent sideways.
The gap between effort and result is the joke.

## Composition

- **Owl, centre-left and huge**: round body, cream face disc, jagged ear
  tufts and cowlicks for the ruffled feathers, teal cafe apron with pocket,
  spoon and a heart pin. Left eye half-shut under a heavy lid with drooping
  lashes and a sliver of pupil escaping; right eye wide, pupil low and
  toward the mug. Blush, sleepy eye-bags, floating Z's.
- **The pour, right**: wing wrapped around a steel milk pitcher, a wobbling
  white milk ribbon falling into an oversized coral ceramic mug (polka dots,
  sleepy-moon decal) that anchors the foreground.
- **The crooked heart**: drawn from the implicit heart curve
  `(u²+v²−1)³ − u²v³ < 0`, rotated ~10°, sheared, with the left side scaled
  out and the right side squeezed, in the coffee's perspective ellipse.
  Big enough to read at thumbnail size.
- **Cafe, kept quiet**: arched window with morning sun and sunbeams, two
  shelves of cups/jars, hanging lamps, bunting, wooden counter with coffee
  beans. Warm cream/peach palette so the teal apron and coral mug pop.

## Judge criteria, in order

1. **On subject** — sleepy owl barista, apron, half-shut eye, ruffled
   feathers, pouring steamed milk into a ceramic mug, crooked heart: all
   present and large.
2. **Character charm** — half-shut eye vs. staring eye, Z's, blush, sweat
   drop, limp hanging wing: drowsy and earnest at once.
3. **Comedic payoff** — the lopsided heart is the biggest white shape on
   the coffee; its tilt and bent tip land instantly against the owl's
   concentration.
4. **Visual clarity** — two subjects (owl, mug), one milk stream, sparse
   background, strong outlines.
5. **Craft** — cohesive storybook style, warm morning light, vignette and
   a whisper of paper grain, anti-aliased edges throughout.

## Technique

Pure Python standard library. Custom rasteriser: SDF-style ellipses,
edge-distance polygons, disc-stamped Bezier strokes, 3×3 supersampling for
the heart, per-row PNG filter selection (None/Sub/Up) with zlib level 9.
Output is a deterministic 1024×1024 PNG under 1 MiB.

## Iteration log

1. First render: heart read as a plain white blob overflowing the mug;
   steam curls crossed the pitcher and read as extra milk streams; apron
   strap looked like a handle over the beak; paper grain pushed the file
   to ~960 KB.
2. Shrunk and re-proportioned the heart (milder shear, added tilt),
   deepened the coffee ellipse, moved steam clear of the pitcher, lowered
   the apron strap, softened the eyelid colour and belly scallops,
   reduced grain (±1) — file dropped to ~687 KB.
3. Tried carving the heart's top notch with a coffee-coloured ellipse;
   it read as a dark eye inside the foam, so it was removed in favour of
   a taller heart with a gentler tilt. Steam moved to the mug's right.
   Final check: owl sleepy and cute, apron/half-shut eye/ruffled feathers
   all visible, milk stream and crooked heart read at a glance.
