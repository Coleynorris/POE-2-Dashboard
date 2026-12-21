# Design rules for the PoE2 Build Dashboard

These are the rules `static/style.css`, `static/index.html`, `static/app.js` and `static/tree.js` follow.
They come from two sources the owner asked to be respected (18 Dec 2026):

- **Impeccable** (impeccable.style, skill v4.13.16): the "Operate" mode for tools and dashboards, its craft
  floor, its layout reference and its list of things to refuse.
- **UI UX Pro Max** (skill v2.15.0): its priority table (accessibility first) and its design-system search,
  which returned "App Shell (sidebar + filterable data + detail panel)", minimal Swiss style, high-contrast
  neutral surfaces, crisp 1px borders and semantic status badges.

Both are installed as Claude Code skills (`impeccable`, `ui-ux-pro-max`) for later design work.

## What the owner pinned (these win over any guideline)

- Orange and black theme.
- Gear shown like poe.ninja, with in-game style hover cards for items.
- The build screen is not one long vertical stack: equipment and the item preview sit on the right,
  and the passive tree is large.

## Where the sources were not followed, and why

- UI UX Pro Max suggested a blue/amber light palette and the Fira Code / Fira Sans fonts. Not used:
  the owner pinned orange and black, the fonts would have to be fetched from Google on every load, and
  Impeccable refuses monospace used as decoration. The system UI font (Segoe UI) is used instead.
- Impeccable's own engine program (downloaded by its launcher) was not run. Its written references were
  read and applied by hand.

## Layout

- **Shell**: a 216px side rail (brand, build switcher, section links with icons) and the content area.
  Below 1024px the rail becomes a bar across the top.
- **Each section has its own address** (`#overview`, `#character`, `#guide`, `#trials`, `#waystones`,
  `#prices`, `#crafting`, `#chat`), so Back, reload and bookmarks work. The current section is marked with
  `aria-current="page"`.
- **Build screen**: a summary header (name, class, guide followed, headline damage, tree / gear set / skill set pickers, each independent),
  then two columns from 1160px wide: left = passive tree, then skills beside buffs and damage types;
  right (340 to 440px) = equipment, item preview, defences. Narrower than 1160px the right column drops
  below the tree. From 2100px wide (the owner's 2560x1440 screen) it is three columns:
  tree | skills, buffs, damage types | equipment, item preview, defences, and the base type size is 18px.
- **The page uses the whole window** (owner's request, 19 Dec 2026: nothing may sit on the left with the
  right side empty). Data pages (build, My character, Trials, Waystones, Prices) fill the width.
  Reading pages (Guide, Crafting, Chat) keep a readable line length and are centred.
- **Equipment**: when the build has a second weapon set, "Weapon set in use: Set I | Set II" sits above the
  figure. The chosen set is shown in the hands and every number on the page is recalculated with it.
- **Passive tree**: height follows the window (520 to 1500px), with a "Full screen" button (Escape leaves).
- **Other pages**: a page header (title, one-line explanation, which build), then content.
  Guide = two columns. Crafting = list of plans on the left, the chosen plan on the right.
  Trials and Waystones = filter chips + search, modifiers in two columns.
- Group by closeness, not by boxes: no card inside a card. Space above a heading is larger than below it.

## Tokens (all in `:root` in style.css)

- Surfaces: `--bg #0b0b0d`, `--shell #101012` (rail), `--panel #151518`, `--panel2 #1c1c20`, `--panel3 #27272c`.
- Lines: `--line #2a2a30`; control borders `--ctl #66666f` (3.2:1 against the panel).
- Text: `--text #ece9e4` (15:1), `--dim #aaa69f` (7.5:1), `--faint #8d8982` (5.2:1). Nothing lighter than
  `--faint` carries text.
- Accent: `--accent #ff7a18`, `--accent2 #ffb14a`; text on an orange button is `--on-accent #1a0d02` (7.3:1).
- Spacing: 4, 8, 12, 16, 24, 32px (`--s1` to `--s6`). Radii 4, 6, 8px. Type scale from 0.75rem to 1.75rem;
  no text below 12px. Numbers use tabular figures.

## Rules

1. **Orange means something.** Only the one main action on a screen, the current selection (build, section,
   filter), links, and the damage bars. Everything else is neutral. Good/bad/warn use their own colours
   together with words ("under cap", "Avoid", "2 levels behind"), never colour alone.
2. **One main button per screen** (`button.primary`). Other buttons are the neutral default.
3. **Flat panels**: 1px border, no gradient text, no glow, no blur, no coloured bar down one side, no
   decorative shadows. Shadows only under things that float over the page (hover cards, the pinned chat box).
4. **Sentence-case labels**. No all-caps tracked labels, no small "kicker" line above a heading.
5. **Icons are one SVG set** (Lucide outlines in the rail). No emoji or unicode glyphs as icons. Game art
   (items, gems, passives) is the exception: it is content.
6. **States**: every control has hover, keyboard focus (2px `--accent2` ring), disabled and busy states.
   Loading shows skeleton bars plus a short status line; errors appear next to what failed, with
   `role="alert"`; empty lists say what is missing and what to do.
7. **Forms**: every field has a visible label; hints go in `placeholder` only as examples.
8. **Motion**: 150 to 250ms, only to show a change of state. No entrance animations.
   `prefers-reduced-motion` turns it off.
9. **Keyboard and screen readers**: the rail is real links and radio buttons; live regions announce
   results (`aria-live`); the tree and hover cards are extras, never the only way to read a value.
10. **The item hover card keeps the in-game look** (owner's request). It is the one place where rarity
    colours and the serif title appear.

## Trade panel (20 Dec 2026)

- Right-side drawer `#tradePanel`, 480 px, above the page; on screens 1500 px and wider the page gets that much
  right padding while it is open so nothing is covered. Esc and the close button close it and return focus to the
  scale button that opened it.
- Scale button `.tradeBtn` on each item tile: 22 px, top-right, dimmed until the tile is hovered or the button has
  focus; aria-label "Find on trade: <name>".
- Two-handle slider `.dual`: two range inputs over one track, the filled part (accent) between the handles
  (`--a`/`--b`); number boxes on both sides for exact values. Rows that are not ticked are dimmed.

## Add a build (20 Dec 2026)

- Left column, under the build list: a dashed "+ Add a build" button (quiet until hovered, accent on hover).
- Native `<dialog>` (modal, Esc closes, focus stays inside), 640 px, two tabs (Build / Extra info, arrow keys
  switch). The primary button stays "Add build" on both tabs so the user can submit from either.
- A build being set up shows in the left column as a small card: spinner, name, current step, Stop. A failed one
  turns red-bordered with the reason and Remove. A finished one gets a green left edge in the list.
- Added builds show an x on hover to take them off the list (with a confirm; the file is kept).
