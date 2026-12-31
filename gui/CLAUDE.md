# Web GUI

`make gui` or `.venv/bin/python -m gui` starts the aiohttp server through
`gui/web/cli.py`. The default address is `127.0.0.1:7865`. Use `--no-browser`
or `--no-daemon` to skip the corresponding startup action.

- `gui/web/app.py` registers the API before the single-page app fallback.
  The Vue 3 frontend uses Kohaku Gems and lives in `web/`. Build it with
  `cd web && pnpm build` for aiohttp to serve `web/dist/`.
- `gui/web/routes/` handles JSON requests and server-sent events. Keep imports
  free of Qt and torch. Run blocking probes and daemon calls off the event loop.
  `services.py` manages TensorBoard and locates or starts the anime_tools panel.
  Catalog inspection stays offline.
- `gui/core/config_io.py` merges Anima defaults, hardware presets and variants.
  `variant_form.py` groups fields and writes overrides. Keep `_SKIP` keys out
  of the form and validation choices under `[[datasets]]`. Form saves rewrite
  TOML and lose comments. UI preferences live in `gui/gui_settings.json`.
- `gui/tabs/preprocess/knobs.py` owns trainer settings. `stage_form.py` adapts
  anime_tools schemas for resize and correction. Store stage overrides under
  `preprocess_overrides.stages` and pass forms as `PREPROCESS_STAGES_JSON`.
- MOSS uses flat request schemas from `library/moss/requests.py` and plans in
  `gui/moss/plans.py`. Preserve nullable defaults when parsing form values.
- `gui/core/submit.py` builds scoped snapshots, environment variables and
  preprocess-to-train chains. Submit GPU jobs through `gui/jobs/daemon.py`.
  Jobs survive browser disconnects. Queue events share a poller per app.
  Job logs and metrics come from `stdout.log` and `progress.jsonl`.
- Keep translation keys and placeholders aligned in `gui/i18n/{en,ko,ja,cn}.py`.
  Field help and guides live in `gui/explanations/`.

Exercise API contracts in `tests/test_web_api.py` with temporary settings and
mocked job submission. Keep form and snapshot tests independent of the browser.
