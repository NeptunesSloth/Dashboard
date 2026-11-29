# Art pipeline: painting the picture lessons and the Home pictures with ComfyUI on the owner's PC

A brief for a Claude Code session running **on the owner's Windows PC**, next to
ComfyUI Desktop. The cloud session that wrote this cannot reach the PC, so this
session does the generating; the owner chooses between variants.

## The machine

- Windows, **NVIDIA RTX 4060 Ti with 8 GB** of video memory.
- ComfyUI Desktop is installed and the **Z-Image-Turbo** template works (tested:
  a 1152x768 picture came out fine). Its models are already downloaded:
  `diffusion_models/z_image_turbo_bf16.safetensors`,
  `text_encoders/qwen_3_4b.safetensors`, `vae/ae.safetensors`.
  The bf16 model is larger than 8 GB, so ComfyUI offloads; the first run is slow.
  Do not switch to the Qwen Image Edit models: they are too big for this card.
- Work folder: `C:\Users\littl\OneDrive\Documents\SectArt` (put clones, scripts,
  variants and contact sheets here).

## Getting set up

1. Clone the repo into the work folder and check out branch
   `claude/brave-volta-6tsola` (`git clone`, then `git checkout`). The pictures
   are in `sect_academy/static/art/` (`pic_<id>.webp`).
2. ComfyUI must be open. Find its local API: try `GET http://127.0.0.1:8000/system_stats`
   (Desktop's default), else port 8188. Everything stays on this machine.
3. Get the exact workflow in **API format**: ask the owner to open the
   Z-Image-Turbo template in ComfyUI and use **Workflow → Export (API)**, saving it as
   `SectArt\zimage_api.json`. Use it as the base (it names the real nodes and
   settings). If it is a subgraph, the export is already flattened.
4. Write one small Python script that, for each job: uploads the reference picture
   (`POST /upload/image`), edits the API JSON (prompt text, size, seed, and for
   repaints swaps the empty-latent input for `LoadImage` → `VAEEncode` using the
   workflow's own VAE, with the KSampler's `denoise` set as below), queues it
   (`POST /prompt`), waits on `/history/<id>`, and downloads the result (`/view`).
   Run jobs one at a time (8 GB card).

## What is painted

The **picture lessons** (`pic_<id>.webp`, below) and, optionally, the **two Home
pictures** (`home_day.webp`, `home_night.webp`: their own section at the end, with
their own prompts). Everything else in the app is drawn by its own code. (Earlier
rounds of this brief painted a game that has since been removed; they are in git
history.)

Z-Image-Turbo uses cfg 1 and ignores a negative prompt, so keep the "no text"
words in the positive prompt. Make **3 variants** of each picture (different
seeds), save them as `variants/<name>_<n>.png`, and build a contact sheet so the
owner can pick.

## This round: repaint the ten lesson pictures in the app's new look

**Why.** The ten paintings in `sect_academy/static/art/` were made for a game the
owner has scrapped, in its style: pixel art at dusk, paper lanterns, red lacquer
pillars, scrolls, topknots. The app now has a different look, "Clay" by day and
"Neptune" by night: warm sand, cream, terracotta, saffron, sage and plum; round,
soft, modelled forms; no pixels. The old paintings clash with it and carry the
theme that was removed. This round repaints all ten. **Compositions stay as in the
table below** (the words and the pin ids do not change); the style and the setting
change.

### Where the round stands

Eight repaints are live with their rings set: body, skeleton, face, clothes, house,
kitchen, meal, sky. **Two need another try** (their candidates are still in
`static/art/next/`, and their lessons keep the old paintings until then):

- **`pic_classroom`**: the desk holds only one writing tool. The lesson names both a
  **pen** and a **pencil**, so both must be on the front-left desk beside the open
  book, clearly different (a pen with a cap or clip, a wooden pencil with a point
  and an eraser end) and well apart from each other and from the book. Everything
  else in the candidate is right: keep the composition.
- **`pic_town`**: nothing reads as the **shop**. One of the five buildings along the
  back (the right-hand one) must be an obvious shop: a wide ground-floor shop window
  with goods on shelves behind the glass, a striped awning over it, a doorway beside
  it; no writing. Keep the bank (columns, coin emblem), the hospital (red cross), the
  school (bell tower), the station with its train, the restaurant, the park, the
  traffic light, the bus stop and the crosswalk as they are in the candidate.

A faint watermark appeared in the bottom-right corner of one picture (the house); it
was painted out here. Check the corners of each variant before choosing it.

### The look

Start every lesson picture's prompt with:

> soft gouache illustration, modelled clay-like forms with gentle shading, rich fine detail, warm late-morning daylight from the upper left, soft umber cast shadows, no outlines, no pixel grid, limited palette of warm sand, cream, terracotta red, saffron yellow, sage green and plum purple,

and end it with:

> no text, no writing, no letters, no numbers, no signs, no watermark

- **The palette** (the app's own): sand `#f1dfc6`, cream `#fff6e6`, terracotta
  `#bd4b26`, saffron `#edb03a`, sage `#2a7468`, plum `#5b2f4b`, dark brown
  `#3a2318`. Other colours are fine where a thing needs them (a red apple, a green
  traffic light, skin, a blue sky), but the picture as a whole should sit in this
  family.
- **Nothing from the old theme**: no paper lanterns, scrolls, lacquer pillars,
  curved tiled roofs, robes, topknots, incense, dusk or night (the right third of
  `pic_sky` is the one night scene). People wear plain modern clothes; rooms and
  streets are ordinary and modern.
- **Daylight, mid-tones.** Each painting is shown in both palettes: in a cream mat
  on a sand page by day, in a deep-blue mat on a near-black page by night. Avoid
  pure white grounds (they glare at night) and very dark pictures (they sink).
- **Not** flat vector art, not a photo, not 3D-render gloss, not pixel art.

### What every picture needs

- **Size**: **1200x900** (4:3). Generate at 1216x912 (or the nearest 4:3 size the
  model likes) and fit to 1200x900.
- **Every named thing large, whole and apart.** The app no longer draws pins or
  labels on the painting: it puts a small hollow ring (16 px) on the exact spot and
  runs a thin line out to a number beside the picture. So nothing needs empty space
  for a label, but each named thing must be big enough that a ring sits clearly on
  it and not on its neighbour, drawn plainly from the front or a gentle
  three-quarter view, with nothing overlapping it.
- **Clean and uncluttered**: few extra props. The charts (`pic_body`,
  `pic_skeleton`, `pic_face`, `pic_clothes`) stand on one flat, even ground with a
  soft contact shadow and nothing else: no room, no furniture, no frame.
- **No text of any kind**: no labels, letters, numbers, arrows, lines or signs, and
  no writing on boards, books, shop fronts or packaging. The blackboard is blank or
  holds a simple drawing.
- **One set, one look**: the ten must look like one hand painted them.

After the opening line put the subject from the table, then: *clean uncluttered
composition, every object large and clearly separated, educational
picture-dictionary illustration*, then the closing line.

### The ten pictures

| File | Subject and composition (the pin order assumes this layout) |
|---|---|
| `pic_body` | **A plain anatomy chart on a flat ground** (no room, no scroll): one young man shown twice, standing, barefoot, short hair, in plain dark shorts, bare-chested: on the left from the **front** (centred about a third of the way across), on the right from the **back** (about two thirds across). Arms held a little away from the sides, fingers slightly spread, feet a little apart. Heads near the top, feet near the bottom; the figures fill the height. |
| `pic_skeleton` | **The same chart, the skeleton**: one human skeleton on the same flat ground, front view, standing, centred, arms a little away from the sides, filling the height. Clear and friendly, not scary (no gore, no horror lighting); the skull, collarbones, breastbone, ribs, spine below the ribs, pelvis, thighbones, kneecaps and shinbones clearly drawn. |
| `pic_face` | **A close front portrait** of a young person with short hair, so the forehead and both ears are clear; the head fills the frame from the top of the hair to the chin; both eyes and eyebrows clear; mouth open wide as if saying "aah" so the upper teeth and the tongue show. Flat ground. |
| `pic_house` | **A cut-away of an ordinary two-storey house**, the front wall removed like a doll's house, centred-left (about 15-75% across). Pitched roof with a chimney on the right of the roof. Upstairs: a **bedroom** on the left (a bed), a **window** in the middle wall, a **bathroom** on the right (a bathtub). Downstairs: a **living room** on the left (a sofa), the **stairs** rising in the middle, the front **door** at the bottom middle, a **kitchen** on the right (a stove and counter). A small **garden** with flowers and a tree outside on the right. |
| `pic_kitchen` | **A modern kitchen from the front, in daylight**: along the back wall a tall **fridge** on the far left, a **stove** with a pot, a **sink** under a small window. In the front half, a wooden **table** laid for one: a white **plate** in the middle, a **fork** to its left, a **knife** to its right, a **spoon** lying across the top of the plate, a **cup** further right; a **chair** at the table's left end. The cutlery large enough to see. |
| `pic_clothes` | **Two people standing side by side** on a flat ground, full length, facing us, dressed for a cold day. Left (about 30% across): a **hat**, a **scarf**, an open **jacket** over a **shirt**, a **belt**, long **trousers**, **shoes**. Right (about 68% across): **gloves** on hands held a little out, a knee-length **skirt**, long **socks** visible above the shoes. |
| `pic_town` | **A small-town street on a clear morning**, seen from a little above. Along the back, five buildings, each obvious **without any writing**: a **bank** (stone columns, a big gold coin emblem), a **hospital** (a red cross symbol), a **school** (a bell tower, a small playground), a **station** (a train at a platform under a canopy), a **shop** (an awning, goods in the window). On the left a **restaurant** (tables outside, steaming bowls); on the right a **park** (trees, a bench, a pond). In front, a road with a striped **crosswalk** in the middle, a **traffic light** on the left of it, a **bus stop** shelter with a waiting bus on the right. |
| `pic_classroom` | **A classroom seen from the back**: on the far wall a large blank **blackboard**, a round wall **clock** up on the right, the **teacher** standing beside the board on the left, a tall **window** on the right wall. In front, a **student** sitting at a desk (right of centre), and an empty **desk** in the front left holding an open **book**, a **pen** and a **pencil** laid apart; a school **bag** on the floor at the far left. |
| `pic_meal` | **A long table of food seen from above** at a slight angle, ten dishes in three loose rows with space between: top row a loaf of **bread**, a bowl of white **rice**, a whole cooked **fish** on a plate, a plate of sliced roast **meat**; middle row two boiled **eggs** in a dish, a red **apple**, a basket of green **vegetables**, a bowl of **soup**; bottom row a glass jug of **water** (left of centre) and a teapot with a cup of **tea** (right of centre). |
| `pic_sky` | **One wide landscape whose sky changes from left to right**: on the left a bright **sun** and a white **cloud** over green hills with a **rainbow**; in the middle a dark storm cloud with falling **rain**, a bolt of **lightning**, and trees bent by the **wind** with leaves blowing; on the right a night sky with **stars** and a crescent **moon** over snowy pines, **snow** falling. Soft transitions; keep each part clear. |

### Step 1: a style test, and the owner's verdict (do this before the other nine)

The look above is untested on this model, and the owner judges pictures by eye
("W" or "L"). Paint three things first, 3 variants each:

1. `pic_body` on a **flat warm-sand ground** (add *on a flat warm sand ground, #e9d3b0*).
2. `pic_body` on a **flat deep sage-green ground** (add *on a flat deep sage-green ground, #2a7468*).
3. `pic_kitchen`.

Show them the way the app frames them, by day and by night:

```bash
python scripts/art_frame_preview.py variants/body_sand_1.png variants/body_sage_1.png variants/kitchen_1.png --out style_test.png
```

and put `style_test.png` beside `sect_academy/static/art/pic_body.webp` (the old
look) for the owner. Ask for two answers: **W or L on the look**, and **sand or
sage** for the charts' ground. If the look is an L, stop: change nothing in the
repo, and write down what the owner said was wrong so the cloud session can revise
the opening line. If the model will not hold the look (pixels, outlines, lanterns
creeping back), say so plainly and show the closest result rather than forcing it.

### Step 2: the other pictures

With a W, paint all ten in that look, the four charts on the chosen ground. Three
variants each and a contact sheet (or `art_frame_preview.py` with every variant);
the owner picks one per picture. Check each chosen picture against its row of the
table: every named thing present, whole, apart from its neighbours, and where the
row says it is (left/right, top/bottom). A picture missing a named thing is not
delivered, however good it looks.

### Delivering a repaint: into `next/`, never over the live picture

A repaint changes where things are, and the pin positions in
`sect_academy/packs/pictures/<id>.yaml` belong to the old painting. A new painting
dropped straight over the old one would show every ring on the wrong spot. So:

- Fit each chosen picture to 1200x900 with Pillow
  (`ImageOps.fit(img, (1200, 900), Image.LANCZOS)`), save as WebP, quality about 82
  (around 150-250 KB), as **`sect_academy/static/art/next/pic_<id>.webp`**. The app
  does not serve that folder, so the lesson keeps its old picture and old pins.
- Do **not** touch `sect_academy/static/art/pic_<id>.webp` or the pin files.
- Keep the PNG originals in the work folder, not in the repo.
- Commit to `claude/brave-volta-6tsola` as "Art: repaint candidate <ids>" and push.
  Pictures can arrive a few at a time.

The **cloud session** then, for each picture: looks at it, sets the pin
coordinates against it, moves it from `next/` into place and commits the painting
and its pins together, so the live lesson is right at every commit.

### Placing the pins (the cloud session's step)

The pin positions are in `sect_academy/packs/pictures/<id>.yaml` (`x`, `y` in
percent of the picture from the top-left): the exact spot the ring sits on.

```bash
python scripts/pin_preview.py body              # pin_preview_body.png: the live painting, a 10% grid and the pins
python scripts/pin_preview.py body --next       # the same against the repaint waiting in static/art/next/
python scripts/pin_preview.py body --lang ja    # labelled with a course's words
python scripts/pin_preview.py body --html pins.html   # drag the pins; copy the printed pins: block back
python scripts/pin_preview.py --all             # every picture
```

Pin ids never change (they are the keys of the learner's progress); only `x` and
`y` move. A lesson whose `pic_<id>.webp` is missing is held back and shown as
"Picture coming soon".

## Home pictures (optional)

Home shows one picture per palette. The app draws both itself as stand-ins
(`sect_academy/static/art.js`: a flat vector still life by day, Neptune by night),
and the two do not match each other. The owner may paint either or both. A painted
one simply takes the drawn one's place: **dropping the file in is the whole step**
(no code change, no restart: reload the page). Delete the file and the drawn one is
back. With neither file the app is exactly as before.

| File | Paint at | Shown at | Where it sits on the page |
|---|---|---|---|
| `sect_academy/static/art/home_day.webp` | **1680x1520** | about 420x380 | By day ("Clay"), inside the terracotta block at the top of Home ("Today"), in its lower right corner, to the right of the day's numbers and the Start button. The block is the flat colour `#bd4b26` (`--hero` in `academy.css`). |
| `sect_academy/static/art/home_night.webp` | **2800x2360** | about 700x590 | By night ("Neptune"), behind the page at its top right corner; the day's numbers stand to its left on open sky, and the streak band crosses under its lower edge. The page there is the flat colour `#050920` (`--bg` by night). |

The names are exact: the app serves these two and the `pic_*.webp` files, nothing
else in the folder. On a narrow window the pictures are shown smaller, and on a
phone not at all.

### What both need

- **Use the prompts below as they are written**, not the lesson pictures' opening
  line (the day still life is close to it; Neptune is not). Z-Image-Turbo ignores a
  negative prompt, so the "no text…" words stay in the prompt.
- **The ground is one exact flat colour, edge to edge**, so the picture has no
  visible edge on the page: `#bd4b26` by day, `#050920` by night (both checked
  against the tokens in `academy.css`; if a token is ever changed, repaint or
  re-level to the new value). After generating, read the four corners with Pillow.
  If the model drifted, level the ground to the exact hex (flood-fill from the
  corners with a small tolerance, or paint the ground over) before saving.
- **Keep the edges clear.** The app fades the picture out at its edges, so that a
  ground a shade off never shows as a box: by day about a tenth of the width and
  height on every side; by night the left sixth and the bottom seventh (the top
  and right edges are the corner of the page and are not faded). Nothing that
  matters may sit in those bands.
- **No text of any kind**, as everywhere.

### Day: the still life

- **The top card stays blank.** The drawn still life has the mark of today's first
  course written on its top card by the app (あ, ñ, Se…). A painting carries no
  text, and the app writes nothing on a painted picture: paint the top card
  completely blank and leave it blank.
- The picture is shown small (420x380) beside large white numerals: clear shapes
  and a calm ground matter more than fine detail in the corners.

> Painterly still life in soft gouache with modelled clay-like forms, rich fine detail, late-morning sunlight from the upper left, warm umber cast shadows, no outlines, no pixel grid. On a flat terracotta-red ground (#bd4b26, the same colour fills the whole background so the picture has no visible edge): a small plum-purple ceramic pot (#5b2f4b) with three broad sage-green leaves, a cream stoneware cup of coffee with two wisps of steam, and a loose stack of three cream flashcards, the top card completely blank and tilted toward the viewer. Behind them a large saffron-yellow disc (#edb03a) like a low sun or a paper lamp. Palette limited to sand, cream, terracotta, saffron, sage and plum. Objects grouped in the lower right, a soft contact shadow under them, nothing cropped. No text, no letters, no people, no animals.

(The plum `#5b2f4b` is the streak band's colour and the saffron `#edb03a` the
second course card's, so the picture belongs to the page.)

### Night: Neptune

- **The composition is fixed by the page**: the planet fills the top right and
  runs off both of those edges; the lower left of the picture is empty space, where
  the page's own text and stars show beside it. As a guide, the drawn stand-in has
  the planet's centre about 80% across and 11% down the frame with a radius of 63%
  of the frame's width: its limb leaves the top edge about 500 px from the left
  and meets the right edge about 1930 px down (of 2800x2360).
- **No stars and no glow in the picture.** The page draws its own stars around
  it, and switches its own sky glow off behind a painted picture.
- The three blues in the prompt are the drawn planet's own.

> Detailed painterly, deep indigo shadows, rich fine detail: the planet Neptune seen close, a huge sphere whose centre lies beyond the top right corner of the picture, so only its lower left part is in frame and its limb sweeps from the top edge down to the right edge. Cold sunlight from the upper left. The lit side in layered blues (#6ea4ff, #2c52cf, #1b2f8c) with long brush strokes following the curved cloud bands, a few thin white cirrus streaks, one dark oval storm. A soft terminator falling to near-black indigo at the lower right, and a thin pale-blue rim of atmosphere on the lit edge. Background flat deep space #050920 with no stars and no nebula. No text, no spacecraft, no rings, no moons.

### Delivering the Home pictures

Make 3 variants of each and a contact sheet, as for the lessons; it helps the
owner to see each variant pasted onto a screenshot of Home (or onto a flat
`#bd4b26` / `#050920` card of the right size) rather than alone. For the chosen
one: fit to the exact size above (`ImageOps.fit(img, size, Image.LANCZOS)`), level
the ground, and save as WebP, quality about 88 (roughly 150-400 KB by day,
300-800 KB by night), with the exact filename, into `sect_academy/static/art/`.
Commit as "Art: Home picture day" / "Art: Home picture night" and push. The tests
and the offline smoke test pass with either picture, both, or neither.
