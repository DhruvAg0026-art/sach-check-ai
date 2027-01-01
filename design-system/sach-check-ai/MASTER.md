# Sach-Check AI — design system

An evidence-first evaluation console: deep navy surfaces, violet selection and action accents, cyan in the overview aurora. Use real job state and evidence, not decorative charts or invented metrics.

## Visual and interaction rules

- Use the four-pixel spacing rhythm, 226px expanded sidebar, 15px panel radius, readable 16px base type and 12px metadata; use tabular figures and local system fonts with multilingual fallbacks. Dark and light palettes are supported.
- Core layout and report styles live in `frontend/src/style.css`; theme and animation overrides are in `frontend/src/motion.css`. Use green, amber and red for recorded semantic states, never as unverified truth/probability indicators.
- Preserve the removal of the redundant Workflows section. The overview should prioritize launching an experiment, actual session metrics, recent jobs, benchmark coverage, reports, execution modes and seed library.
- Use native controls, visible keyboard focus, dialog focus trap/return, 44px touch targets on small screens and the compact mobile navigation dock. Keep all existing routes available in the drawer.
- Preserve raw claims, source details, citations, review state, Unicode, exports, cancellation and exact denominator/null semantics. Keep Mock, Saved and Live visibly distinct.

## Motion and component behavior

| Pattern | Rule |
|---|---|
| Aurora / blurred heading reveal | Isolated, lightweight CSS in the overview; never animate evidence text continuously |
| SpotlightCard / ClickSpark | Local pointer-driven feedback; no remote scripts, shaders or animation runtime dependency |
| StatusMark / stage shimmer | Animate only genuine running work; stop for stale, cancelling and terminal states. Adjacent text remains authoritative. |
| Number and report reveal | Reveal the exact existing value without interpolating counts or percentages |
| Mobile dock and dialog | Maintain touch and keyboard navigation, focus return and reduced-motion support |

The motion preference is browser-local and can be paused in the overview or Settings. Honor OS reduced-motion and provide legible static print output. Retain light/dark themes.

The quick launcher passes a validated question and language through navigation state, not the URL; opens the existing Arena form in Mock; and does not submit any request until the user confirms the form. Custom inputs remain exploratory, and live capability/confirmation gates remain unchanged. The overview's workflow illustration is descriptive, not a completed experiment or progress signal.

## Upstream design references and licensing

Design guidance was adapted from Damir Sokolovsky's [Unslop](https://github.com/heydamir/unslop/tree/86c7e48a902b3ebab404a79489efdf16ae068773) (CC BY 4.0), [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/c5bf3c9af7498dd38ffc0cf74b3c244208d42ea6) (MIT), and David Haz's [React Bits](https://github.com/DavidHDev/react-bits/tree/4c1952cc331503abf366deb89df63eaca81f74d3) (MIT + Commons Clause). See [the component adaptation notice](../../frontend/licenses/react-bits.txt). Components were adapted into React/CSS rather than importing a new runtime dependency.

Optional developer-only installation from the repository root (Git, Python 3 and GitHub access required):

```powershell
py -3 scripts/install_design_skills.py
py -3 scripts/install_design_skills.py --check
```

The installer copies pinned skill folders and upstream licenses into ignored `.agents/skills/`; it does not run downloaded scripts or overwrite existing skill folders. Restart Codex after installation. Inspect upstream executable files before running them. The deployed application does not depend on the skills being installed.
