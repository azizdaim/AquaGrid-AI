---
name: AquaGrid AI
description: A city water network drawn as a cyanotype works drawing, with the research report read on the paper beside it.
colors:
  print: "#1f4e9c"
  print-deep: "#163a78"
  print-water: "#3d6fbf"
  on-print: "#ffffff"
  on-print-2: "#c8d7f2"
  paper: "#f5f2ea"
  paper-2: "#ebe6d8"
  ink: "#1a1f2b"
  ink-2: "#4a4f5c"
  rust: "#a3461f"
  rule: "rgba(26,31,43,.22)"
  rule-print: "rgba(255,255,255,.38)"
typography:
  display:
    fontFamily: "'Source Serif 4', Georgia, serif"
    fontSize: "clamp(28px, 2.5vw, 38px)"
    fontWeight: 600
    lineHeight: 1.18
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "'Archivo Narrow', 'Arial Narrow', sans-serif"
    fontSize: "26px"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "0.02em"
  title:
    fontFamily: "'Source Serif 4', Georgia, serif"
    fontSize: "20px"
    fontWeight: 600
    lineHeight: 1.3
  body:
    fontFamily: "'Source Serif 4', Georgia, serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "'Archivo Narrow', 'Arial Narrow', sans-serif"
    fontSize: "13px"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "0.12em"
  numeral:
    fontFamily: "'Archivo Narrow', 'Arial Narrow', sans-serif"
    fontSize: "28px"
    fontWeight: 700
    lineHeight: 1
    fontFeature: "tnum"
  data:
    fontFamily: "'Archivo Narrow', 'Arial Narrow', sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.3
    fontFeature: "tnum"
  log:
    fontFamily: "ui-monospace, 'SF Mono', Menlo, Consolas, monospace"
    fontSize: "13px"
    fontWeight: 400
    lineHeight: 1.5
rounded:
  none: "0px"
spacing:
  xs: "6px"
  sm: "12px"
  md: "18px"
  lg: "28px"
  xl: "56px"
components:
  button-play:
    backgroundColor: "{colors.on-print}"
    textColor: "{colors.print}"
    rounded: "{rounded.none}"
    size: "38px"
  button-play-hover:
    backgroundColor: "{colors.on-print-2}"
  button-step:
    backgroundColor: "{colors.print}"
    textColor: "{colors.on-print}"
    rounded: "{rounded.none}"
    size: "38px"
  button-step-hover:
    backgroundColor: "{colors.print-deep}"
  title-block-cell:
    backgroundColor: "{colors.print}"
    textColor: "{colors.on-print}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "8px 12px 10px"
  section-band:
    backgroundColor: "{colors.print}"
    textColor: "{colors.on-print}"
    typography: "{typography.headline}"
    rounded: "{rounded.none}"
    padding: "10px 14px"
  status-panel:
    backgroundColor: "{colors.paper-2}"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "14px 16px"
---

# Design System: AquaGrid AI

## Overview

**Creative North Star: "The Cyanotype Works Drawing"**

The page is a waterworks plan as it was once copied: a Prussian-blue print with white linework, and the report read on the unexposed paper beside it. The print holds the network drawing and the controls; the paper holds the argument. Nothing is a card or a metric tile. Containers are ruled title-block cells and ruled rows, the way a drawing sheet is divided.

Density is that of an engineering sheet: thin rules, tabular figures, small tracked drafting capitals for every label, and a serif only where something is meant to be read. State is drawn, not coloured: a broken pipe is a struck cross, a district below its minimum gets a dashed ring, held water is hatched, the hospital carries a cross. Every mark has a text label in the legend or the table.

**Key Characteristics:**
- Two materials only: blue print (drawing, controls, section openers) and cream paper (reading).
- Square corners everywhere; 1.5px structural rules, 1px hairlines.
- Drafting capitals (Archivo Narrow) for labels, headings and numbers; Source Serif 4 for reading.
- Marks carry state; rust appears only on failure, always next to a mark or a verdict word.
- Motion is water moving in pipes, nothing else.

## Colors

A two-material palette: Prussian-blue print and its white linework, against warm unexposed paper and dark ink, with one rust for failure.

### Primary
- **Prussian Print** (print): the print surface (sticky drawing aside, section bands), bars in the 24-hour strip, passing interval bars, link and focus colour on paper. The `--blue` custom property is an alias of this value for ink-on-paper use.
- **Deep Print** (print-deep): empty reservoir body in the drawing, step-button hover, and the research-question headline on paper.
- **Print Water** (print-water): stored water inside reservoir tanks. Fill only, never text.

### Secondary
- **Failure Rust** (rust): failure marks only: the "Did not hold" verdict, failing interval bars, the below-minimum tag in the district table, the broken-pipe hatch under the 24-hour strip.

### Neutral
- **White Linework** (on-print): all text and linework on the print, play button face.
- **Faded Linework** (on-print-2): secondary text on the print (title-block labels, sheet numbers, reservoir levels).
- **Unexposed Paper** (paper): page ground for the report column. This cream is sanctioned as the drawing's paper; the detector's cream-palette rule is waived for it in `.impeccable/config.json`.
- **Paper Shade** (paper-2): framed panels on paper (legend, status line, decision log), select menus.
- **Drafting Ink** (ink): body text, structural rules on paper, the mean tick and zero line in interval figures.
- **Ink Grey** (ink-2): captions, table heads, nav links, axis text.
- **Hairline** (rule) / **Print Hairline** (rule-print): 1px row dividers on paper and on the print.

### Named Rules
**The Two Materials Rule.** A surface is either print (blue, white type) or paper (cream, ink type). No third surface colour, no gradients beyond the print's 5px exposure grain (`radial-gradient(rgba(255,255,255,.06) 1px, transparent 1.2px)`).

**The Rust Beside a Mark Rule.** Rust never stands alone as a signal. It colours a failure that is already shown by a mark or a word ("Did not hold", a dashed ring, a hatch band with its caption).

**The Tested Pairs Rule.** Every text pair is held at 4.5:1 or better by `tests/test_dashboard.py` (ink, ink-2, rust, blue on paper; on-print and on-print-2 on print; on-print on print-deep). A new text pair joins that test.

## Typography

**Display Font:** Source Serif 4 (with Georgia)
**Body Font:** Source Serif 4 (with Georgia)
**Label/Mono Font:** Archivo Narrow (with Arial Narrow) for drafting; system monospace for the decision log only

**Character:** Archivo Narrow is the drawing's lettering: condensed, capitalised, tracked, with tabular figures. Source Serif 4 is the report's voice. Both are self-hosted variable woff2 files in `assets/fonts`, embedded as data URLs by `export_demo.py` so the page works offline.

### Hierarchy
- **Display** (Serif 600, clamp(28px, 2.5vw, 38px), 1.18): the research question only, in Deep Print.
- **Headline** (Narrow 700, 26px, 1.2): section names inside the blue section bands.
- **Title** (Serif 600, 20px, 1.3): hypothesis titles and sub-heads.
- **Body** (Serif 400, 17px, 1.6, max 68ch): reading text; the lede steps up to 19px.
- **Label** (Narrow 600, 12–14px, 0.06–0.14em, uppercase): sheet strip, title-block labels, table heads, nav, sheet numbers, verdicts.
- **Numeral** (Narrow 700, 28px, tabular): the hour clock in the title block.
- **Data** (Narrow 500–600, 15px, tabular): hypothesis results, interval rows, drawing labels (22px / 18px in SVG).
- **Log** (mono 13px, 1.5): the per-hour decision log, nowhere else.

### Named Rules
**The Lettering and Reading Rule.** Anything a draftsman would letter (labels, headings on bands, numbers, controls) is Archivo Narrow. Anything a reader reads in sentences is Source Serif 4.

**The Figures Line Up Rule.** Every number in a table, meter, clock or interval uses tabular figures.

## Layout

A two-column sheet: the blue print aside (57fr) is sticky at full viewport height and stacks a sheet strip, the SVG network drawing (flex fill), and a four-cell title block holding the controls. The paper report column (43fr) scrolls beside it with padding `28px clamp(24px,4vw,56px) 64px`; text sections cap at 68ch and open 56px apart.

Each section opens with a blue printed band carrying the section name at left and "Sheet N of 5" at right; the header nav numbers the same five sheets. Rhythm steps are 6 / 12 / 18 / 28 / 56px.

Responsive: below 1100px the print stops being sticky and stacks above the report, the drawing takes `min(70vw, 520px)` and the title block folds to two columns with the clock cell spanning both. Below 640px the drawing's secondary SVG labels and alternate strip ticks hide (the district table carries the numbers), drawing labels scale up, and interval figures move under their labels. Below 520px the sheet strip drops its second line and hypothesis rows collapse to two columns.

## Elevation & Depth

Flat. There are no shadows anywhere. Depth comes from material (print vs paper), from ruled frames (1.5px ink or white borders), and from Paper Shade panels set into the paper.

### Named Rules
**The Drawn Not Lifted Rule.** Separation is a rule line or a change of material, never a shadow or blur.

## Shapes

Square corners throughout (0px): buttons, cells, panels, bands, meters, tanks. Borders are 1.5px for structure (title-block grid, panel frames, section and table rules) and 1px for row hairlines. Round forms are reserved for the drawing's own marks: junction dots, district circles, dashed below-minimum rings, round pipe caps.

## Components

### Buttons
- **Shape:** 38px square, square corners, 1.5px white border, 16px inline SVG glyph (filled triangle and bar paths).
- **Play:** white face with print-blue glyph; hover to Faded Linework. Swaps to a pause glyph and label while playing.
- **Step (previous / next hour):** transparent on the print, white glyph; hover fills Deep Print.
- **Focus:** 2px outline offset 3px, white on the print, blue on paper.

### Inputs / Fields
- **Selects:** live in title-block cells; transparent, white Narrow 600 17px, 1px print-hairline underline, a drawn chevron of two gradient triangles. Options render ink on paper.
- **Hour slider:** native range with white accent colour, under the clock.

### Navigation
- Header row on paper: the "AquaGrid AI" wordmark (Narrow 700 18px, 0.14em caps) and five section links in Narrow 600 14px caps, Ink Grey, turning blue and underlined on hover. 1.5px ink rule beneath.

### Title Block (signature)
- The drawing's control panel: a ruled grid of cells (three equal, one 1.5x) with 1.5px white borders, each cell a small caps label over a value. Holds scenario, policy, rationing and the hour clock with play controls.

### Section Band (signature)
- A print-blue strip with the exposure grain, white headline at left and Faded Linework "Sheet N of 5" at right. The only place blue print appears inside the paper column.

### Marks and Legend (signature)
- States are marks with labels: struck cross on a dashed pipe = broken pipe; dashed ring = below minimum; white hatch over a tank = water held back by rationing; plus inside a district circle = critical (hospital); meter bar = share served; flow line width = units this hour. The legend panel on Paper Shade draws each mark in Prussian Print beside its text.

### Interval Rows
- Hypothesis evidence as ruled rows: label, an SVG interval bar (8px, blue if it passed, rust if not), the mean as an ink tick, a 1.5px zero line, optional blue ±1 band at 12% opacity, and the numeric interval right-aligned.

### Motion
- CSS only. Pipe flow dashes (`stroke-dasharray: 1 13`) animate only while the day plays and only under `prefers-reduced-motion: no-preference`; duration scales with how full the pipe is. Tank and meter fills transition transform over 0.3s with `cubic-bezier(.16,1,.3,1)`. Smooth scroll is turned off under reduced motion.

## Do's and Don'ts

### Do:
- **Do** keep every surface either Prussian print with white type or cream paper with ink type.
- **Do** show every state as a drawn mark with a text label; colour only reinforces it.
- **Do** use rust only for failure, beside a mark or a verdict word.
- **Do** letter labels, headings on bands and all numbers in Archivo Narrow with tabular figures; set reading text in Source Serif 4 at 17px / 1.6 within 68ch.
- **Do** divide space with 1.5px structural rules and 1px hairlines, square corners.
- **Do** add any new text colour pair to the contrast test at 4.5:1.
- **Do** keep motion to water in pipes while playing, gated on reduced-motion preference.

### Don't:
- **Don't** use cards, metric tiles, rounded corners or shadows.
- **Don't** signal state with hue alone.
- **Don't** introduce a third surface colour or decorative gradients beyond the print's exposure grain.
- **Don't** use monospace outside the decision log.
- **Don't** animate anything other than the flow dashes and the tank and meter fills.
