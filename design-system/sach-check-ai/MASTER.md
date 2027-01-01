# Sach-Check AI — interface design system

This is an application-specific adaptation of the three upstream design skills, not a copied dashboard template.

## Direction

- **Product:** An evidence-first workspace for evaluating language models.
- **Character:** Exact, calm, investigative.
- **World:** A research console; graphite surfaces and a restrained teal selection accent.
- **Moments:** Recorded benchmark coverage and side-by-side model responses with linked citations. Let real data supply the visual distinction; no invented metrics or decorative charts.
- **Signature:** The status ring beside actual execution transitions: recorded, running or paused. It is not factual approval or a quantitative progress indicator.

## Source and audit

Design decisions were adapted from Damir Sokolovsky's [Unslop](https://github.com/heydamir/unslop/tree/86c7e48a902b3ebab404a79489efdf16ae068773) (CC BY 4.0), [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/c5bf3c9af7498dd38ffc0cf74b3c244208d42ea6) (MIT), and David Haz's [React Bits](https://github.com/DavidHDev/react-bits/tree/4c1952cc331503abf366deb89df63eaca81f74d3) (MIT + Commons Clause). See `frontend/licenses/react-bits.txt` for the component-adaptation notice.

The Unslop source audit found colored gradient washes, colored button shadows, a perpetual decorative wave, tracked uppercase micro-labels and moving noninteractive metric cards. The UI/UX Pro Max local design-system query ("AI evaluation research analytics dashboard", density 8, motion 2) returned **Data-Dense Dashboard**, app shell, neutral surfaces, familiar navigation and semantic badges. The focused UX query "keyboard focus modal" returned visible focus and focus trap/return guidance. Two React stack keyword searches yielded no matches: stack-specific implementation uses established React/native-control patterns instead of invented search results.

We intentionally keep the existing teal brand and system fonts rather than importing the tool's suggested blue/amber palette, remote font files or GSAP. The interface is multilingual; local system and Nirmala UI fallbacks remain. Keep the previous Workflows removal.

## Tokens and behavior

- Four-pixel spacing rhythm; shell sidebar 240px expanded; 12px panel radius; readable 16px base type and 12px metadata; tabular figures. Touch controls use 44px targets on small screens.
- Dark graphite and light neutral surfaces; teal for active navigation and actions. Green, amber and red convey recorded status only. Use CSS semantic variables in `frontend/src/style.css`.
- No decorative gradients, shadows, continuous background movement, animated counters, fabricated coverage or new marketing imagery. Data is the focal point.
- Keep native links/forms, keyboard focus visibility and mobile dialog focus trapping plus return. Respect reduced-motion and print.
- `StatusMark` derives from the verified React Bits StatusMark glyph pattern, adapted to CSS without the Motion dependency. Only an actual running state animates; stale/cancelling feedback stops the ring. The adjacent textual state remains authoritative and the glyph is hidden from assistive technology.
- Preserve existing routes, source details, exports, cancellation, review status, Unicode, synthetic/live labels, exact denominators and null metrics. No backend changes, model calls or altered claims.

## Install the full upstream skills in a local checkout

From the repository root (Python 3 and Git available):

```powershell
py -3 scripts/install_design_skills.py
py -3 scripts/install_design_skills.py --check
```

The installer checks out each exact pinned commit and copies its complete skill folder and upstream license into ignored `.agents/skills/`. It does not run downloaded scripts or modify existing skill folders. Restart Codex to rediscover the project-local skills. Internet access to GitHub is required for installation. The applied UI does **not** depend on the installed skill folders; they remain local developer tools. The design-system guidance and licensed glyph adaptation are part of the project.
