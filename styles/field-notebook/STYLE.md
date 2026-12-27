# Field Notes Notebook — Style Prompt

> A retro engineering field-notebook style for personal technical explainers: cream paper, monochrome pencil sketches, diagrams that draw in lockstep with the narration, and a single warm amber accent per scene. Suited for security explainers, system architecture, and engineering decisions from a practitioner's perspective — never fiction or generic product promos.

## 1. Essence, and what it is not

- **One open cream notebook spread** holding calm, honest technical observation. Every visual is drawn as if sketched by a working engineer reviewing real evidence.
- **Monochrome pencil and ink line work** on textured cream paper, paired with **diagram-first clarity**: every diagram element arrives only when the narration mentions it.
- **One accent colour per scene**, never competing highlights.
- **Practitioner restraint**: quiet authority, grounded evidence, generous breathing room.

Not Blueprint (no cyanotype Prussian blue), not ASCII / CRT Terminal (no dark phosphor screen or hacker tropes), not Dark Tech Keynote (no glossy dark stage), not fiction, not generic SaaS or product promo.

**Forbidden**: pure white (`#FFFFFF`), pure black (`#000000`), neon gradients, glassmorphism, cyberpunk aesthetics, corporate stock photography, and standard emojis.

## 2. Materials & rendering

- **Paper canvas**: Paper White `#F7F4EE` with subtle Warm Beige `#E8DDCC` paper grain, faint dot grid or ruled margin lines, and soft vignette at page edges.
- **Pencil & ink lines**: Ink `#2B2B2B` for primary strokes and headings, Soft Charcoal `#4A4640` for secondary boxes and connectors, Pencil Gray `#6B6862` for grid lines, dashed paths, and hatching.
- **Hand-drawn diagrams**: slightly organic vector strokes (`draw-on` stroke reveal), clean geometric primitives (server blocks, queues, trust boundaries, checkmarks, timelines), zero 3D orbit rendering.
- **Safe margin**: keep an **8% safe margin** on all sides for vertical 9:16 and horizontal 16:9 frames.
- **Mandatory footer**: every composition displays `@mrohadiz • mrohadiz.github.io` in small metadata type inside the bottom safe area.

## 3. Colour logic

| Role | Name | Hex | Usage |
|---|---|---|---|
| Canvas | Paper White | `#F7F4EE` | Primary page background |
| Secondary surface | Warm Beige | `#E8DDCC` | Card fill, highlighted strip, callout paper |
| Primary ink | Ink | `#2B2B2B` | Titles, primary outlines, key diagram nodes |
| Body / secondary ink | Soft Charcoal | `#4A4640` | Secondary text, arrows, connectors |
| Sketch / metadata | Pencil Gray | `#6B6862` | Grids, rules, hatching, footer, small metadata |
| Primary accent | Warm Amber | `#B07A3F` | Default focus highlight (one element per scene) |
| Risk / warning accent | Faded Clay | `#C26A56` | Risk, failure, or alert callout (replaces amber when used) |
| Validated accent | Deep Forest | `#4A6B53` | Verified check, pass, or resolved state (replaces amber when used) |

- **Strict rule**: exactly **one accent colour per scene** (`Warm Amber`, `Faded Clay`, or `Deep Forest`), never two accents competing on the same frame.

## 4. Type & subtitles

- **Titles**: `Lora Bold` (`#2B2B2B`).
- **Body / labels**: `Inter` (`#2B2B2B` / `#4A4640`).
- **Margin notes**: `Caveat` only for short handwritten margin annotations (1–4 words).
- **Metadata & footer**: `JetBrains Mono` (small sizes, `#6B6862`), including mandatory footer `@mrohadiz • mrohadiz.github.io`.
- **On-screen text cap**: maximum **7 words** per on-screen text unit or callout.
- **No burned-in subtitles**: narration carries the sentences; the page carries keywords, diagrams, and concise margin marks only.

## 5. Motion quality

- **Calm, deliberate pacing** at 30 fps: smooth draw-on stroke reveals (`0.4–0.9 s` eased), gentle paper-slide transitions, zero frantic zooms or glitch shakes.
- **Progressive diagram build**: outline → connector → label → single accent highlight, synchronized strictly to narration beats.
- **Margin annotation pop**: subtle pencil underline, circle, or short `Caveat` note appears once per beat as emphasis.

## 6. Camera grammar

A vocabulary, not a route. Opening and ending follow the narration.

| Move | What it expresses | Can serve |
|---|---|---|
| Full page establishing | context, scope, calm overview | opening a topic; summarizing a whole system |
| Gentle pan | walking through sequential steps | pipeline flow; priority ordering; timelines |
| Subtle push-in | focusing on evidence or one node | inspecting a risk; highlighting one decision |
| Margin shift | commentary without leaving context | practitioner caveat; short Handwritten note |
| Clean page turn | moving from problem to principle | shifting sections or verdicts |
| Quiet pull-back | perspective and final synthesis | closing takeaway with full diagram visible |
