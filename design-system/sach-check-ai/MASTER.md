# Sach-Check AI — interface design system

This is an application-specific adaptation of the three upstream design skills, not a copied dashboard template.

## Direction

- **Product:** An evidence-first workspace for evaluating language models.
- **Character:** Exact, calm, investigative.
- **World:** A research console; deep navy surfaces and a violet selection accent, with cyan confined to the hero aurora. The approved animated redesign is intentionally more expressive than the earlier refinement.
- **Moments:** Recorded benchmark coverage and side-by-side model responses with linked citations. Let real data supply the visual distinction; no invented metrics or decorative charts.
- **Signature:** The status ring beside actual execution transitions: recorded, running or paused. It is not factual approval or a quantitative progress indicator.

## Source and audit

Design decisions were adapted from Damir Sokolovsky's [Unslop](https://github.com/heydamir/unslop/tree/86c7e48a902b3ebab404a79489efdf16ae068773) (CC BY 4.0), [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/c5bf3c9af7498dd38ffc0cf74b3c244208d42ea6) (MIT), and David Haz's [React Bits](https://github.com/DavidHDev/react-bits/tree/4c1952cc331503abf366deb89df63eaca81f74d3) (MIT + Commons Clause). See `frontend/licenses/react-bits.txt` for the component-adaptation notice.

The Unslop source audit found colored gradient washes, colored button shadows, a perpetual decorative wave, tracked uppercase micro-labels and moving noninteractive metric cards. The UI/UX Pro Max local design-system query ("AI evaluation research analytics dashboard", density 8, motion 2) returned **Data-Dense Dashboard**, app shell, neutral surfaces, familiar navigation and semantic badges. The focused UX query "keyboard focus modal" returned visible focus and focus trap/return guidance. Two React stack keyword searches yielded no matches: stack-specific implementation uses established React/native-control patterns instead of invented search results.

The approved redesign supersedes the earlier restrained-teal palette. We keep system fonts rather than importing remote fonts or an animation library. The interface is multilingual; local system and Nirmala UI fallbacks remain. Keep the previous Workflows removal.

## Tokens and behavior

- Four-pixel spacing rhythm; shell sidebar 226px expanded; 15px panel radius; readable 16px base type and 12px metadata; tabular figures. Touch controls use 44px targets on small screens.
- Dark navy and light periwinkle-neutral surfaces; violet for navigation and actions. Green, amber and red convey recorded status only. The palette and motion overrides are in `frontend/src/motion.css`; core layout and report styling remain in `style.css`.
- Use an isolated, low-cost CSS Aurora in the overview hero and simple gradient action buttons. No decorative animation in evidence text. Motion may be paused from the hero or Settings and honors OS reduced-motion, with static, legible print output. Never animate fabricated data or intermediate metric values.
- Keep native links/forms, keyboard focus visibility and mobile dialog focus trapping plus return. A compact phone-only quick-navigation dock links to Overview, Arena, Benchmark and History; all routes remain in the drawer. Respect reduced-motion and print.
- `StatusMark` derives from the verified React Bits StatusMark glyph pattern, adapted to CSS without the Motion dependency. Only an actual running state animates; stale/cancelling feedback stops the ring. The adjacent textual state remains authoritative and the glyph is hidden from assistive technology.
- Preserve existing routes, source details, exports, cancellation, review status, Unicode, synthetic/live labels, exact denominators and null metrics. No backend changes, model calls or altered claims.

## Approved motion redesign

- Overview: large two-line heading, direct mock question draft, equal-height evaluation workflow, exact session metrics, paired recent jobs/benchmark, preserved reports, execution modes and seed library.
- The quick launcher passes a validated question and language in browser navigation state, not in the URL, and opens the existing Arena form in Mock mode. No request starts until a user explicitly submits that form. Custom questions remain exploratory, and live execution retains its existing confirmation and capability gates.
- React Bits source files inspected at the pinned commit: SpotlightCard (pointer-relative gradient), ClickSpark (radial particle geometry), Aurora, BlurText, ShinyText, CountUp, AnimatedContent, AnimatedList, and Dock. Our application-specific React/CSS adaptations use no additional npm runtime dependencies or shaders. Spotlight and sparks use local pointer events; headings and reports reveal on entry; actual running stage text shimmers; stale/terminal stages do not. The number reveal intentionally does not interpolate counts or accuracy; the exact observed number is always exposed. The overview workflow is descriptive, not fabricated execution progress.
- Mobile navigation, actual report controls and keyboard focus remain accessible. The motion preference is browser-local and can disable all animation immediately, including ambient movement.

## Install the full upstream skills in a local checkout

From the repository root (Python 3 and Git available):

```powershell
py -3 scripts/install_design_skills.py
py -3 scripts/install_design_skills.py --check
```

The installer checks out each exact pinned commit and copies its complete skill folder and upstream license into ignored `.agents/skills/`. It does not run downloaded scripts or modify existing skill folders. Restart Codex to rediscover the project-local skills. Internet access to GitHub is required for installation. The applied UI does **not** depend on the installed skill folders; they remain local developer tools. The design-system guidance and licensed glyph adaptation are part of the project.
