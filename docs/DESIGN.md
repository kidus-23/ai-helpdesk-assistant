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

## Polish pass (2026-12-07)

Applied frontend-design, web-design-guidelines, accessibility-guard,
ui-interaction-basics, animate, animation-performance, animation-vocabulary,
choreograph, emil-design-eng, minimalist-ui, high-end-visual-design, gestures,
break-ui, and refactor-and-critique-loop guidance. Dial settings: variance 4,
motion 3, density 5 — a trust-first work tool, not a marketing surface.

| Before | After | Why |
| --- | --- | --- |
| Google Fonts `@import` at runtime | `next/font/google` with `IBM_Plex_Sans` and `IBM_Plex_Mono`, `display: swap` | Removes render-blocking third-party fetch and avoids layout shift |
| `--muted #9AAAB8`, `--danger #D2654C` | `--muted #A9BBC9`, `--danger #E98A72`, brighter `--signal`/`--verified` | Keeps all text/surface pairs above WCAG AA 4.5:1 |
| Plain "Loading…" text | Skeleton rows with a compositor-only shimmer | Shows structure while data loads; shimmer is transform-based |
| `animation: ... ease-out` on canvas | `var(--ease-out)` (`cubic-bezier(0.23,1,0.32,1)`), 200ms | Stronger, faster-feeling entrance from the agreed token |
| Tab underline snapped between states | `::after` scaleX transform from the left, 200ms | Cheap, interruptible state indication |
| No press feedback | `:active { transform: scale(0.98) }` on all buttons | Doherty threshold: feedback on frame 1 |
| Hover styles always on | Gated by `@media (hover: hover) and (pointer: fine)` | Prevents phantom hover states on touch |
| Reduced motion removed all animation | Reduced variant drops movement, keeps opacity | Comprehension without positional motion |
| Header version text wrapped at 320px | Hidden below 520px | Clean mobile header |
| "Use the list on the left" on mobile | Responsive copy: "Select a ticket from the list above" | Correct guidance at every breakpoint |
| Rail cut rows off mid-glyph | Bottom fade mask and `scrollbar-gutter: stable` | Visible scroll affordance, no layout jitter |
| Tabs only in React state | Tab synced to `?tab=` in the URL | State is deep-linkable |
| Proportional numerals | `font-variant-numeric: tabular-nums` on mono/chips/counts | Numbers no longer jitter |
| No copy affordance on closure | Copy button holds "Copied" for 1.2s with `aria-live` | Confirmed success is perceivable |

Animation gate: the only motion is action-driven (tab switch, button press,
panel entrance) plus the loading skeleton. No keyboard-triggered or 100+/day
action animates. All motion uses `transform`/`opacity`, stays under 300ms, and
has a reduced-motion variant. Timeline: canvas is the lead (0ms, 200ms fade and
6px rise); tabs and buttons react to user actions only; skeleton shimmer is a
single loop halted under reduced motion. Nothing staggers on high-frequency UI.

Screenshots were reviewed at 1440x900 and 320x720. What held up: heading
balance, evidence-on-paper treatment, chip hierarchy, no horizontal overflow,
and full keyboard reachability with visible focus rings. No gesture-only
actions were introduced; every action remains a native button or link.
