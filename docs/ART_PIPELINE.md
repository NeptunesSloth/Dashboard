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
their own look and prompts). The rest of the app is plain: no backdrops, portraits
or scenes. (Earlier rounds of this brief painted a game that has since been
removed; they are in git history.)

The ten lesson pictures share one look, and a new one should match them: painterly
pixel-art, softly lit at dusk, warm lamp light against deep indigo shadows, rich
fine detail; not bright, flat or vector. Start every lesson picture's prompt with (the two Home pictures do **not** take
this line: see their section):

> detailed painterly pixel-art, dusk, warm lamp light, deep indigo shadows, rich fine detail,

and end with:

> no text, no writing, no characters, no letters, no signs, no watermark

Z-Image-Turbo uses cfg 1 and ignores a negative prompt, so keep the "no text"
words in the positive prompt. Make **3 variants** of each picture (different
seeds), save them as `variants/<name>_<n>.png`, and build a contact sheet so the
owner can pick.

## Delivering

For each chosen picture: crop/resize to the final size with Pillow
(`ImageOps.fit(img, size, Image.LANCZOS)`) and save as WebP, quality about 82
(a picture should land around 150-250 KB), straight into
`sect_academy/static/art/` with the exact filename above. Keep the PNG originals
in the work folder, not in the repo.

Then commit to `claude/brave-volta-6tsola` ("Art: repaint <names>") and push. If
Python and the requirements are installed, run `python -m pytest -q` first. The cloud session will pull, check sizes, set the pins and run the offline
smoke test.

## The picture lessons

The language courses now have **picture lessons**: the learner drags words onto
numbered pins on a painting, taps the pin a word names, or types the word for a lit
pin. Ten paintings serve all five languages (the same picture and pin positions for
Spanish, French, Mandarin, Japanese and Korean). Until a painting exists its lesson
is held back and shown as "Picture coming soon", so each one can land on its own.

### What every picture needs

- **File**: `sect_academy/static/art/pic_<id>.webp`, **1200x900** (4:3). Generate at
  1216x912 (or the nearest size the model likes, 4:3) and fit to 1200x900.
- **Readable at phone size.** The picture is shown about 360 px wide on a phone.
  Every labelled thing must be **large, clearly visible and separated** from its
  neighbours (no two labelled things touching), drawn plainly from the front or
  a gentle three-quarter view, with nothing overlapping it.
- **Clean and uncluttered**: a plain, dark, softly lit background (deep indigo,
  a faint lamp glow), few extra props. Leave a little empty space round each
  labelled thing: the app marks it with a small ring and runs a line out to a number beside the picture.
- **No text of any kind**: no labels, letters, numbers, arrows, lines, signs, or
  writing on scrolls, boards, books or shop fronts (the app draws the pins and
  labels itself). The blackboard is blank or holds a simple drawing.
- **The same look** as the other pictures in `static/art` (see above). Modern
  everyday objects (a fridge, a bus stop, a traffic light) are fine: draw them
  in the same painterly style, softly lit at dusk.

Start each prompt with the usual opening line, then the subject from the table,
then: *clean uncluttered composition, plain dark background, every object large
and clearly separated, centred, educational picture-dictionary illustration*, and
end with the usual *no text, no writing, no letters, no signs, no watermark*. Make
3 variants each and a contact sheet.

### The ten pictures

| File | Subject and composition (the pins assume this layout) |
|---|---|
| `pic_body` | **An anatomy chart**: an old unrolled paper scroll on a dark table, showing one young person twice, standing, barefoot, in plain short trousers and bare-chested: on the left from the **front** (centred about a third of the way across), on the right from the **back** (about two thirds across). Arms held a little away from the sides, fingers slightly spread, feet a little apart. Head at the top of the scroll, feet near the bottom; the figures fill the height. |
| `pic_skeleton` | **The same anatomy scroll, the skeleton**: one human skeleton, front view, standing, centred, arms a little away from the sides, filling the height. Clear, friendly, not scary (no gore, no horror lighting); the skull, collarbones, breastbone, ribs, spine below the ribs, pelvis, thighbones, kneecaps and shinbones clearly drawn. |
| `pic_face` | **A close front portrait** of a young person, the head filling the frame from the top of the hair (tied in a topknot) to the chin, ears visible, both eyes and eyebrows clear, mouth open wide as if saying "aah" so the upper teeth and the tongue show. Plain dark background. |
| `pic_house` | **A cut-away of a two-storey house**, the front wall removed like a doll's house, centred-left (about 15-75% across). Pitched roof with a chimney on the right of the roof. Upstairs: a **bedroom** on the left (a bed), a **window** in the middle wall, a **bathroom** on the right (a bathtub). Downstairs: a **living room** on the left (a sofa), the **stairs** rising in the middle, the front **door** at the bottom middle, a **kitchen** on the right (a stove and counter). A small **garden** with flowers and a tree outside on the right. |
| `pic_kitchen` | **A kitchen from the front**: along the back wall a tall **fridge** on the far left, a **stove** with a pot, a **sink** under a small window. In the front half, a wooden **table** laid for one: a white **plate** in the middle, a **fork** to its left, a **knife** to its right, a **spoon** lying across the top of the plate, a **cup** further right; a **chair** at the table's left end. The cutlery large enough to see. |
| `pic_clothes` | **Two people standing side by side**, full length, facing us, dressed for a cold evening. Left (about 30% across): a **hat**, a **scarf**, an open **jacket** over a **shirt**, a **belt**, long **trousers**, **shoes**. Right (about 68% across): **gloves** on hands held a little out, a knee-length **skirt**, long **socks** visible above the shoes. Plain dark background. |
| `pic_town` | **A town street at dusk**, seen from a little above. Along the back, five buildings, each obvious **without any writing**: a **bank** (stone columns, a big gold coin emblem), a **hospital** (a red cross symbol), a **school** (a bell tower, a small playground), a **station** (a train at a platform under a canopy), a **shop** (an awning, goods in the window). On the left a **restaurant** (tables outside, steaming bowls); on the right a **park** (trees, a bench, a pond). In front, a road with a striped **crosswalk** in the middle, a **traffic light** on the left of it, a **bus stop** shelter with a waiting bus on the right. |
| `pic_classroom` | **A classroom seen from the back**: on the far wall a large blank **blackboard**, a round wall **clock** up on the right, the **teacher** standing beside the board on the left, a tall **window** on the right wall. In front, a **student** sitting at a desk (right of centre), and an empty **desk** in the front left holding an open **book**, a **pen** and a **pencil** laid apart; a school **bag** on the floor at the far left. |
| `pic_meal` | **A long table of food seen from above** at a slight angle, ten dishes in three loose rows with space between: top row a loaf of **bread**, a bowl of white **rice**, a whole cooked **fish** on a plate, a plate of sliced roast **meat**; middle row two boiled **eggs** in a dish, a red **apple**, a basket of green **vegetables**, a bowl of **soup**; bottom row a glass jug of **water** (left of centre) and a teapot with a cup of **tea** (right of centre). |
| `pic_sky` | **One wide landscape whose sky changes from left to right**: on the left a bright **sun** and a white **cloud** over green hills with a **rainbow**; in the middle a dark storm cloud with falling **rain**, a bolt of **lightning**, and trees bent by the **wind** with leaves blowing; on the right a night sky with **stars** and a crescent **moon** over snowy pines, **snow** falling. Painterly, soft transitions; keep each part clear. |

### After painting: placing the pins

The pin positions are **best guesses for the compositions above**, in
`sect_academy/packs/pictures/<id>.yaml` (`x`, `y` in percent of the picture from
the top-left). Do not try to make the painting fit the pins exactly; paint the
best picture, deliver it, and the **cloud session sets the pin coordinates by
looking at the image**. To check them:

```bash
python scripts/pin_preview.py body              # pin_preview_body.png: the painting, a 10% grid and the pins
python scripts/pin_preview.py body --lang ja    # labelled with a course's words
python scripts/pin_preview.py body --html pins.html   # drag the pins; copy the printed pins: block back
python scripts/pin_preview.py --all             # every picture
```

Pin ids never change (they are the keys of the learner's progress); only `x` and
`y` move. Commit each delivered painting as "Art: picture <id>"; the lesson opens
on the next start of the app.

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

- **The house opening line does NOT apply here.** "detailed painterly pixel-art,
  dusk, warm lamp light…" is for the lesson pictures. These two are not pixel art
  and not dusk: use the prompts below as they are written. Z-Image-Turbo ignores a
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
