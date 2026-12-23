---
name: FinSight
description: Your money as a bank passbook
colors:
  bg: "#FAFAFA"
  ink: "#16171A"
  muted: "#5C5E65"
  line: "#E2E2E5"
  rule: "#C4C4C9"
  chip: "#EDEDEF"
  copper: "#C8693A"
  copper-text: "#A4471E"
  good: "#2F6B4A"
  bad: "#A3302A"
  cover: "#16171A"
  on-cover: "#FAFAFA"
  cover-muted: "#A8A8AE"
  cover-line: "#44454A"
  cover-copper: "#E08A5A"
  bg-dark: "#111214"
  ink-dark: "#ECECEE"
  muted-dark: "#A3A3A9"
  line-dark: "#28292D"
  rule-dark: "#4C4D53"
  chip-dark: "#1D1E21"
  copper-dark: "#E08A5A"
  good-dark: "#86C9A0"
  bad-dark: "#F08A80"
typography:
  figure:
    fontFamily: "Anek Latin, system-ui, sans-serif"
    fontSize: "152px"
    fontWeight: 700
    lineHeight: 0.86
    letterSpacing: "-0.015em"
  page-title:
    fontFamily: "Anek Latin, system-ui, sans-serif"
    fontSize: "clamp(44px, 5.4vw, 80px)"
    fontWeight: 700
    lineHeight: 0.88
    letterSpacing: "-0.02em"
  heading:
    fontFamily: "Anek Latin, system-ui, sans-serif"
    fontSize: "30px"
    fontWeight: 650
    lineHeight: 1.05
  body:
    fontFamily: "Anek Latin, system-ui, sans-serif"
    fontSize: "16px"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Anek Latin, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
rounded:
  small: "4px"
  control: "9px"
  book: "14px"
components:
  button:
    backgroundColor: "{colors.bg}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    height: "44px"
    padding: "0 18px"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.bg}"
    rounded: "{rounded.control}"
    height: "44px"
    padding: "0 18px"
  input:
    backgroundColor: "{colors.bg}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    height: "46px"
    padding: "0 12px"
---

# FinSight design

## Overview

FinSight shows your money as a bank passbook. Every screen is a page or a pair of
facing pages in one ruled book, with a stitched fold down the middle and month tabs
on the edge. An entry has a date, details, money out, money in and a running
balance, the same five columns an Indian bank prints.

The signed-in pages answer a question before they show a chart. The overview opens
with what you have, what you saved this month and what needs a look, in that order.

All values live at the top of `static/style.css`. Components use the tokens, so
change a value there and nowhere else.

## Colors

The palette is called Ink & Copper: near-black ink on a neutral white, with one
copper accent. The names below are the CSS custom properties.

| Token | Light | Dark | Used for |
| --- | --- | --- | --- |
| `--bg` | `#FAFAFA` | `#111214` | The page |
| `--ink` | `#16171A` | `#ECECEE` | Text, rules, solid bars, control borders, the main button |
| `--muted` | `#5C5E65` | `#A3A3A9` | Secondary text |
| `--line` | `#E2E2E5` | `#28292D` | The rule under every entry |
| `--rule` | `#C4C4C9` | `#4C4D53` | The stitched fold, dashed "expected" rules |
| `--chip` | `#EDEDEF` | `#1D1E21` | Closed tabs, hollow bars, hovered rows |
| `--edge` | `#16171A` | `#4C4D53` | The outline of the book and its tabs |
| `--copper` | `#C8693A` | `#E08A5A` | Focus rings and the open tab |
| `--copper-text` | `#A4471E` | `#E08A5A` | Links and the saved figure |
| `--good` | `#2F6B4A` | `#86C9A0` | A change in your favour |
| `--bad` | `#A3302A` | `#F08A80` | Red pen: unusual, overspent, delete |
| `--cover*` | ink with copper | the same roles | Dark cover pages: landing, sign-in, errors |

- The page is a neutral white. Beside copper, any yellow in it reads as cream.
- `--copper` reaches 3.7:1 on the light page, which is enough for a ring or a fill
  and too little for text. Copper text is always `--copper-text`.
- Text is at least 4.5:1 in both themes.
- Red and green always come with a word, an arrow or a sign. Minus is U+2212.

## Typography

One family, Anek Latin, served from `static/fonts/`. It has a width axis, so the
same typeface sets wide body text and condensed figures.

- Big figures and page titles are 78% wide, weight 700. A big figure takes its size
  from its own length (`.fit .fig`), so ₹52,34,56,795.90 fits a 320 px phone.
- Figures in tables are 84% wide and tabular, right-aligned, so the digits line up.
- Page headings are 30 px on desktop and 27 px on a phone. Body text is 16 px.
- Secondary text is 13 to 15 px. Only the year on a month tab, chart axis amounts
  and keyboard hints are 12 px.

## Layout

- Two facing pages share one `.spread`. Reading pages, category review and
  categories use a single page (`.spread.one`).
- The book has the same margin on both sides, and is at most 1300 px wide.
- Up to 1180 px wide, the pages stack. Half of a narrower screen cannot hold five
  columns with amounts in crores.
- Up to 1180 px, a month's page shows its name, one line with in, out and saved,
  and then the entries. The summary, filters and chart wait behind Month summary.
- Up to 760 px, an entry's details take the first line and its figures sit in
  their columns on the second. A tab bar at the bottom holds Overview,
  Transactions, Categories, Goals and Import.
- Past 12 months the tabs group by year, and only the open year lists its months.
- `scroll-padding` keeps a focused field clear of the bars fixed to the bottom. If
  a bar grows, raise it.

## Elevation & Depth

Pages are flat. Depth comes from the book's outline, the fold and the tabs behind
the open one. The command menu and the Undo toast float over the page, so those
two have a shadow (`--shadow-pop`).

## Shapes

Corners are softly rounded, from three tokens:

| Token | Size | Used for |
| --- | --- | --- |
| `--r-s` | 4 px | Chart bars, keyboard hints, small marks |
| `--r` | 9 px | Buttons, fields, selects, tabs, messages |
| `--r-l` | 14 px | The book and the command menu |

Inside a bordered control, subtract the border (`calc(var(--r) - 1.5px)`) so the two
curves run parallel. Outlines are 1.5 px. Icons are drawn with a 2 px stroke and
square ends.

## Components

**Entries.** `templates/_ledger.html` draws every table of entries, including the
sample on the landing page. The category under an entry is a select that looks like
text until you point at it. On a touch screen it is always marked as a control.

**Running balance.** It counts from the first imported entry, because the app has no
opening balance. Wherever it is the main figure, the page says "Your bank's own
balance may differ." It is hidden when a filter or an order by amount would make it
misleading.

**Marks.** An unusual amount gets a red pen ring and "18× usual". A payment that
repeats gets a loop and "Monthly". Marks sit on the entry itself, and opening one
shows the reason. Only a repeating payment can be dismissed. The overview shows the
biggest unusual amount large with the ring, then "2 more".

**Pencil.** Payments that are expected but have not happened are grey with a dashed
rule.

**Charts.** `templates/_charts.html` draws them as HTML, with one meaning per style:

| Style | Meaning |
| --- | --- |
| Solid ink | Money in |
| Hollow | Money out |
| Dashed outline | Expected |

Bars start at ₹0. Pointing at a bar puts its figures in the line above the chart.
Every chart has "Show the numbers", which opens the same data as a table. When
there are too many months to fit, the chart scrolls sideways and starts at the
latest one.

**Buttons.** Outlined by default. One button on a page may be solid ink, and the
landing page's cover has the only copper one.

**Motion.** The pen ring on the overview draws itself once, in 0.7 s. Buttons press
to 98%. The command menu opens at once because it is a keyboard action. With
`prefers-reduced-motion` the Undo toast still fades, and nothing moves.

**Touch.** Controls are at least 44 px high and fields use 16 px text, so iOS does
not zoom. Hover styles apply only with a mouse or trackpad.

**Keyboard.** Every control shows a 2 px copper ring. There is a skip link, the tabs
are plain links, and the command menu opens with Ctrl K or `/`.

## Do's and Don'ts

- Do set a new page inside `.bk` > `.book` > `.spread` > `.pg`.
- Do use the `|inr`, `|fig` and `|day` filters for amounts and dates.
- Do write what a mark means in words beside it.
- Don't add gradients, glows, glass, paper texture or emoji.
- Don't lay out content as a row of matching cards.
- Don't put a small label above a heading.
- Don't use a second accent colour, or give a chart its own colours.
- Don't load anything from another site or add an inline `<script>` or `<style>`.
  The Content-Security-Policy blocks both.
