---
name: django-metrika
description: Django Admin traffic reports and their English documentation.
colors:
  blue: "#417690"
  navy: "#264b5d"
  link: "#1b627f"
  gold: "#f5dd5d"
  ink: "#173441"
  quiet: "#496574"
  line: "#cbdbe2"
  paper: "#f2f7f9"
  white: "#ffffff"
typography:
  headline: {fontSize: "clamp(2.2rem, 4.5vw, 3.6rem)", fontWeight: 600, lineHeight: 1.18, letterSpacing: "-.03em"}
  title: {fontSize: "clamp(1.45rem, 3vw, 1.8rem)", fontWeight: 600, lineHeight: 1.18, letterSpacing: "-.03em"}
  body: {fontFamily: "system-ui, sans-serif", fontSize: "1rem", lineHeight: 1.6}
  code: {fontFamily: "Consolas, 'Liberation Mono', monospace", fontSize: ".93em", lineHeight: 1.65}
  report-title: {fontSize: "1.125rem", fontWeight: 600}
  report-note: {fontSize: ".8125rem"}
rounded:
  admin-field: "4px"
  docs-field: ".25rem"
spacing:
  filter-gap: ".75rem"
  inset: "1rem"
  code-inset: "1.25rem"
  report-section: "2rem"
  guide-section: "clamp(2rem, 4vw, 3.5rem)"
components:
  filter-date: {rounded: "{rounded.admin-field}", height: "2.25rem", padding: ".35rem .5rem"}
  apply: {backgroundColor: "{colors.blue}", textColor: "{colors.white}", rounded: "{rounded.admin-field}", height: "2.25rem", padding: ".35rem 1rem"}
  navigation: {backgroundColor: "{colors.navy}", textColor: "{colors.white}"}
  route-select: {backgroundColor: "{colors.white}", textColor: "{colors.ink}", rounded: "{rounded.docs-field}", padding: ".5rem .75rem"}
  copy-code: {backgroundColor: "{colors.white}", textColor: "{colors.ink}", rounded: "{rounded.docs-field}", padding: ".5rem .75rem"}
  daily-sample: {backgroundColor: "{colors.paper}", textColor: "{colors.ink}"}
  daily-sample-bar: {backgroundColor: "{colors.blue}"}
  daily-sample-bar-hover: {backgroundColor: "{colors.navy}"}
---

# Design System: django-metrika

## Overview

**Creative North Star: "The Django Traffic Ledger"**

The report belongs to Django Admin. Filters, daily bars and tables share one reading surface, so staff can compare counts across sections.

The English guide carries the same chart into a wider reading rhythm. Section headings sit beside instructions, with commands set apart from prose.

**Key Characteristics:**
- Blue bars on pale plots
- Tabular figures paired with exact values
- Native controls and thin dividers

## Colors

- **Primary:** Admin blue fills the light-theme Apply button and sample bars. Breadcrumb navy frames the guide. Its deeper link blue distinguishes inline actions.
- **Secondary:** Django gold marks the brand, navigation hover and selected text background in the guide.
- **Neutral:** Ink and muted slate separate counts from dates. Pale paper and fine blue-gray lines define plots on white.

**The Host Theme Rule.** Use Django variables for report surfaces, text and borders. Bars inherit `--link-fg` and `--link-hover-color`; the fixed palette belongs to the guide and light-theme examples.

## Typography

Inherit Admin type for the report. Use semibold section titles and smaller notes for dates and context. The guide pairs system text with monospace examples. Limit introductions to 67ch and instructions to 72ch.

**The Figure Rule.** Use tabular numerals throughout reports and samples. Align numeric table cells to the end and keep each value on one line.

## Layout

- **Admin:** Cap the report at 76rem. Filters step from seven columns to four at 1400px and two at 860px. Tables fit side by side when each has 28rem plus a shared 2rem gap. At 480px, share bars move above percentages.
- **Guide:** Center content at 90% width, up to 66rem. The chart spans the wrapper. Instructions use a 1:3 grid with a 3rem gutter. At 46rem and below, stack headings over prose, give the route control its own row and wrap dates below bars.

## Elevation & Depth

Flat, without shadows. Tinted filter strips, ruled plots and dark code blocks separate tasks.

## Shapes

Keep bars, tables and code blocks square. Round only the field and button corners slightly.

## Components

- **Filters:** Align labels above Admin fields and Apply along their baseline. Controls grow to 2.75rem at 860px. The guide's route selector updates counts, scale and total together.
- **Daily traffic:** Cap bars at 5rem wide. Hovering a column shows the localized date and selected metric above the plot, aligned toward the center to keep edge labels in view. Admin exposes counts in “Daily values” and labels only the endpoints beyond seven days. The guide prints counts above bars and skips height transitions for reduced motion.
- **IP distributions:** Align two 200px rings above their tables. The left ring counts attributed opens; the right counts distinct IPs. Match each row marker to its slice. Below 27rem, show the region below the country and the share below the count.
- **Navigation and focus:** Underline presets, disclosures and inline links. Use a 2px link-colored focus outline offset 3px in Admin and a 3px current-color outline offset 4px in the guide.
- **Code:** Wrap long commands inside the block. When clipboard support is available, place Copy code below it and show feedback in the button.

## Do's and Don'ts

- **Do** keep exact counts available without hovering.
- **Do** let long route names wrap before numeric columns.
- **Don't** use gold to encode traffic volume.
- **Don't** replace missing daily values with zero.
