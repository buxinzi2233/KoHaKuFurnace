---
name: gui-changes
description: Recipes for common changes to the Kohaku Gems Web UI (Vue 3 + Pinia + aiohttp) across all three model lines (Anima, MOSS-Image, Qwen-Image-2.1) — adding a field, variant, preset, or language; wiring daemon job submission; and enforcing Kohaku Gems design-system primitives. Load before making changes under gui/ or web/.
---

# GUI common-change recipes

Architecture overview: `gui/CLAUDE.md` (backend) and `web/src/styles/kohaku-gems.css` (design system).

## Core invariants

- **Never import `torch` or `PySide6` in `gui/web/` or `gui/qwen21/` / `gui/moss/`**: the Web UI must start cleanly in lightweight (no-torch) venvs (`tests/test_web_api.py::test_web_gui_imports_no_torch_or_pyside6`).
- **Three-line parity (`anima`, `moss`, `qwen`)**: every model line shares the exact same shell (`WorkbenchShell`, `WorkbenchNav`), workflow stage order (`Workstation → Curation → Preprocess → Train → Test → Line Extensions`), unified parameter editor (`ParameterEditor` + `DynamicField`), sticky footer (`FormActions` teleported into `#wb-footer-slot`), and live console (`LiveConsoleDock`). Differences between lines live in their parameter schemas and line-specific extensions only.
- **Kohaku Gems primitives**:
  - Path inputs always use `PathInput.vue` (never bare `<BrowseButton>`).
  - Search inputs always use `SearchInput.vue`.
  - Long option lists (`>5` choices) and topbar/settings/console selectors use `KgSelect.vue`.
  - Immediate toggles use `<input type="checkbox" role="switch">`; form toggles saved on Save use standard checkboxes.
  - Errors render in place via `InlineError.vue` (`.kg-note.failed`), never in auto-dismissing toasts (`ToastItem['tone']` excludes `'coral'`).
  - Destructive confirmations use `ConfirmDialog.vue` with `destructive` (`.kg-btn.final` verb-matching button). Reversible actions use `app.toast(..., 'sage', undoFn)`.
  - Never override official `.kg-tab::before/::after`, `.kg-input:focus`, or `.kg-btn` nowrap rules in `workbench.css`.

## Common recipes

- **Add a MOSS or Qwen field**:
  1. Add the field to `library/moss/requests.py` or `library/qwen21/requests.py` — `gui/web/routes/_line_helpers.py::request_schema()` picks it up automatically.
  2. Add localized labels & help in `gui/moss/strings.py` or `gui/qwen21/strings.py` (and `web/src/i18n/{cn,en,ja,ko}.ts` if shared).
  3. Map its group placement in `web/src/utils/lineGroups.ts` (unknown keys fall back cleanly to `other`).
- **Add an Anima training field**:
  1. Add the key to `configs/base.toml` (or method TOML) and update `gui/core/config_io.py` (`_SKIP` / `_BASIC`) if needed.
  2. Add localized labels in `web/src/i18n/{cn,en,ja,ko}.ts` (`field.<key>`) and field help in `gui/explanations/guides/<lang>/_fields.json`.
- **Add a built-in hardware preset**:
  - Anima: `configs/presets.toml`; MOSS / Qwen: `gui/core/presets.py` (`_MOSS`, `_QWEN`) + localized `preset.label.<id>` / `preset.desc.<id>` in `web/src/i18n/{cn,en,ja,ko}.ts`.
- **Add or update a UI string or guide**:
  - Update all four locales in `web/src/i18n/{cn,en,ja,ko}.ts` with matching keys and `{placeholder}` names (`kohaku-gems.guard.test.ts` enforces 4-locale parity and CJK-free `en.ts`).
  - Guide snippets under `gui/explanations/guides/<lang>/*.html` must avoid inline `style=` attributes and use Kohaku Gems callout markup (`<div class="kg-note waits"><div class="words"><p>…</p></div></div>`).
- **Change daemon job submission**:
  - Anima training/preprocess/test: `gui/core/submit.py` & `gui/web/routes/anima.py`.
  - MOSS / Qwen pipelines: `gui/web/routes/moss.py`, `gui/web/routes/qwen.py`, and shared `/api/daemon/enqueue-pipeline` in `gui/web/routes/daemon.py`.
- **Verify changes**:
  - Frontend: `cd web && pnpm typecheck && pnpm test && pnpm build`
  - Backend: `.venv/bin/python -m pytest tests/test_web_api.py -q`
