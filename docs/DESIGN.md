# Interface design direction — investigation console

Two-pass design plan. Subject: IT support triage under time pressure. The
primary job is to let an employee separate what is *recorded* from what is
*suggested*, and to make approval an intentional act.

## Pass one: tokens

Color (4–6 core values):

| Token | Hex | Role |
| --- | --- | --- |
| `--ink` | `#101820` | Page ground, deep navy-slate (not black) |
| `--surface` | `#18222D` | Panels and rails |
| `--line` | `#2E3D4B` | Hairline structural dividers |
| `--paper` | `#F5F2EA` | Quoted evidence and source text only |
| `--signal` | `#E9A23B` | Attention, freshness, focus ring |
| `--verified` | `#3FA7A0` | Evidence-backed provenance |
| `--danger` | `#D2654C` | Stale, denied, destructive intent |

Text: `--text #E8EDF2`, `--muted #9AAAB8`. Paper text: `#1B242C`.

Type: `IBM Plex Sans` for interface text and headings, `IBM Plex Mono` for
ticket IDs, timestamps, feature values, and policy labels. No third family.
Headings 600/−0.02em, body 14–15px/1.55, prose measure under 80 characters.

Layout: fixed 288px ticket rail on the left, investigation canvas on the
right; on narrow screens the rail collapses above the canvas. Left-aligned
throughout. Hairlines and 2px radii instead of rounded-card shadows.

```
+---------------------------------------------------------------+
| header: name    identity select    policy: local_sensitive     |
+-------------+-------------------------------------------------+
| ticket rail | ticket title / INC-id / priority                 |
| ----------- | provenance line: source · cached · freshness     |
| INC-1001    | ------------------------------------------------ |
| INC-1002    | Overview | Evidence | Investigation | Closure    |
| INC-1006    |                                                 |
| ...         | [body]                                          |
+-------------+-------------------------------------------------+
```

Principles: recorded evidence sits on paper; generated alternatives stay on
dark ground with a dashed edge; numbered markers only on the true step
sequence; one load-time reveal, then motion only in response to actions.

## Pass two: critique against generic defaults

- The page is **not** cream: warm paper is reserved for quoted records, so it
  carries meaning instead of being a background trend.
- Accent is amber for attention and teal for verified evidence; terracotta is
  used only for denial/staleness, not as a decorative wash.
- No ALL-CAPS eyebrows, no decorative `01/02/03`, no `→` appended to labels,
  no middle-dot meta strings used as filler. Meta strings here are real data.
- No identical rounded cards with soft shadows: hierarchy comes from rules,
  spacing, and the single paper panel.
- Motion budget: one 180ms entrance for the canvas; expansions and approvals
  animate only after a click; `prefers-reduced-motion` disables both.

The resulting identity is a workbench, not a marketing page: dense, quiet,
and explicit about the origin of every claim.
