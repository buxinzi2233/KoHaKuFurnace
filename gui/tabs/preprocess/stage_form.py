"""Trainer-side stage schemas, field metadata, defaults and persistence.

Dests the trainer's chain fills at run time (:data:`TRAINER_FIELDS`) are hidden
like the bound roots. The form travels to ``tasks.py`` as ``{dest: value}``
under :data:`STAGE_VALUES_ENV`, where ``scripts/tasks/_common.request_from_form``
fills the roots and builds the request through ``build_argv``.
"""

from __future__ import annotations

from typing import Any

from gui.tabs.preprocess.knobs import STAGES_KEY, Knob

__all__ = [
    "ALWAYS_PERSIST",
    "STAGE_IDS",
    "STAGE_VALUES_ENV",
    "TRAINER_FIELDS",
    "argv_for",
    "choice_label_for",
    "help_for",
    "is_visible",
    "knob_for",
    "label_for",
    "load_stage_schemas",
    "load_stage_values",
    "merge_stages_into_meta",
    "persistable_values",
    "seeded_defaults",
    "visible_fields",
]

STAGE_IDS: tuple[str, ...] = ("resize", "correct")
"""The stages the Preprocessing tab draws a form for (the cache-side ones;
curation stages are the ``anime_tools`` panel's)."""

STAGE_VALUES_ENV = "PREPROCESS_STAGES_JSON"
"""The env var a preprocess job receives its stage forms in: a JSON
``{stage_id: {dest: value}}``. Read by
``scripts/tasks/_common.gui_stage_values``."""

# ``--apply`` comes from ``build_argv``'s ``apply`` keyword (the run bar),
# whatever the form sends, so it gets no row.
_RUN_BAR_FIELDS: frozenset[str] = frozenset({"apply"})

# Kinds edited as csv text and sent as a list (``masks``: the SAM stage's
# ``ROLE:KIND:VALUE`` region list).
_LIST_KINDS: frozenset[str] = frozenset({"list", "masks"})

TRAINER_FIELDS: dict[str, frozenset[str]] = {
    # stage id → dests the trainer's chain fills itself (hidden from the form,
    # like a bound root). ``scripts/tasks/preprocess.py`` / ``masking.py`` set
    # them on the request after ``build_argv``.
    "resize": frozenset({"recursive", "skip", "excluded_dir"}),
    # The variant sidecar knobs are the TextCachingSection's (trainer-side TE
    # cache), the tokenizer dirs are resolved on the trainer side.
    "correct": frozenset(
        {
            "recursive",
            "caption_shuffle_variants",
            "caption_tag_dropout_rate",
            "caption_tag_randomize_rate",
            "qwen3",
            "t5_tokenizer_path",
        }
    ),
    "masks_sam": frozenset({"recursive"}),
}

SHOWN_BOUND: dict[str, frozenset[str]] = {
    # stage id → bound dests this trainer form shows anyway. A SAM rule card
    # carries its own scope: ``make mask`` runs each card as one request with
    # the card's ``path_pattern`` as the run's setting.
    "masks_sam": frozenset({"path_pattern"}),
}

FIELD_ORDER: dict[str, tuple[str, ...]] = {
    # Rows listed here come first, in this order; the rest follow in schema order.
    "resize": (
        "target_res",
        "resize_crop_anchor",
        "resize_crop_margins",
        "freefit_max_ratio",
        "overwrite",
        "workers",
    ),
    "masks_sam": ("path_pattern", "masks", "threshold", "dilate"),
}

ALWAYS_PERSIST: dict[str, frozenset[str]] = {
    # Written to ``[variant.stages.<id>]`` even at the seeded default: the
    # tiers are what a user looks for in the profile (see
    # ``test_preprocess_knob_contract_matches_fixture``).
    "resize": frozenset({"target_res"}),
}

_PP_SEEDS: dict[str, dict[str, str]] = {
    # stage id → {dest: configs/preprocess.toml key}. The user-owned TOML is
    # the lowest-priority default for these (the CLI's ``make preprocess``
    # reads the same keys), so the form opens on what the CLI would run.
    "resize": {
        d: d
        for d in (
            "target_res",
            "freefit_max_ratio",
            "resize_crop_anchor",
            "resize_crop_margins",
        )
    },
    "autotag": {
        "mode": "caption_autotag_mode",
        "min_confidence": "caption_autotag_min_confidence",
    },
    "correct": {
        d: d
        for d in (
            "caption_insert_no_artist",
            "caption_trigger_word",
            "caption_trigger_at_front",
            "caption_drop_groups",
        )
    },
}


# -- Qt-free ---------------------------------------------------------------


def load_stage_schemas() -> dict[str, dict]:
    """Every stage's schema keyed by id, built in-process from the request
    classes (~0.1 s, torch-free). Lazy import so the module stays cheap for a
    GUI that never opens a stage form."""
    from anime_tools.gui.stages import load_schemas

    return load_schemas()


def is_visible(field: dict, stage_id: str | None = None) -> bool:
    """Whether a schema field is the form's to show. Bound fields (dataset
    roots, ⚙ Settings values, report / mask tails) are filled by ``build_argv``
    from the trainer's roots; ``auto`` fields (``--device``) are never sent;
    a ``PANEL_FIELDS`` dest (``overridable``) or a :data:`SHOWN_BOUND` one is
    bound *and* shown; the
    trainer-owned dests (:data:`TRAINER_FIELDS`) are filled by the chain."""
    dest = field["dest"]
    if field.get("auto") or dest in _RUN_BAR_FIELDS:
        return False
    sid = stage_id or ""
    if dest in TRAINER_FIELDS.get(sid, frozenset()):
        return False
    if field.get("overridable") or dest in SHOWN_BOUND.get(sid, frozenset()):
        return True
    return not (
        field.get("root")
        or field.get("setting")
        or field.get("report")
        or field.get("mask")
    )


def visible_fields(schema: dict) -> list[dict]:
    """The schema's form rows — :data:`FIELD_ORDER` first, then declaration
    order — ``advanced`` and ``gate`` kept on each dict for the renderer."""
    sid = schema.get("id", "")
    fields = [f for f in schema.get("fields") or () if is_visible(f, sid)]
    order = FIELD_ORDER.get(sid)
    if not order:
        return fields
    rank = {dest: i for i, dest in enumerate(order)}
    return sorted(fields, key=lambda f: rank.get(f["dest"], len(rank)))


def argv_for(
    schema: dict,
    values: dict[str, Any],
    *,
    roots: dict[str, str] | None = None,
    settings: dict[str, str] | None = None,
    report_root: str | None = None,
    mask_root: str | None = None,
    apply: bool = False,
) -> list[str]:
    """``{dest: value}`` → the stage's argv, via the package's ``build_argv``:
    coerced field by field, read into the request (its ``__post_init__``
    raises ``ValueError`` here, before any job is submitted) and spelled back
    with ``to_argv()`` (a value at the request default is omitted).

    ``roots`` maps the package's root names (``src`` / ``dst`` / ``masks`` /
    ``master`` / ``out``) to the trainer's directories; ``settings`` carries
    ``path_pattern`` / ``tagger_dir`` / ``checkpoint`` / ``prompt_embed``;
    ``report_root`` / ``mask_root`` are joined to each stage's own tail.
    """
    from anime_tools.gui.stages import build_argv

    return build_argv(
        schema,
        values,
        apply=apply,
        roots=roots,
        settings=settings,
        report_root=report_root,
        mask_root=mask_root,
    )


# -- i18n (overlay keyed <stage_id>.<dest>, English from the schema) ---------


def _overlay(field: dict, stage_id: str) -> dict:
    if not stage_id:
        return {}
    from gui.explanations import stage_field

    return stage_field(f"{stage_id}.{field['dest']}") or {}


def label_for(field: dict, stage_id: str = "") -> str:
    """The label: the overlay's for the current language, else the schema's
    ``label`` (the flag, or the dest for a ``store_false`` switch so a ticked
    box always means *on*) humanised."""
    text = _overlay(field, stage_id).get("label")
    if text:
        return str(text)
    raw = str(field.get("label") or field["dest"]).lstrip("-")
    return raw.replace("-", " ").replace("_", " ")


def help_for(field: dict, stage_id: str = "") -> str:
    """The help: the overlay's, else the flag's ``--help`` text."""
    text = _overlay(field, stage_id).get("help")
    return str(text) if text else str(field.get("help") or "")


def choice_label_for(field: dict, choice: Any, stage_id: str = "") -> str:
    """An enum item's label: the overlay's ``choices`` map, else the value."""
    choices = _overlay(field, stage_id).get("choices") or {}
    return str(choices.get(str(choice)) or choice)


# -- field → Knob ------------------------------------------------------------


def knob_for(field: dict, section: str = "") -> Knob:
    """Adapt a schema field to the trainer's ``Knob`` vocabulary.

    ``kind`` maps onto the knob table's vocabulary; an int/float whose default
    is ``None`` becomes a ``str`` knob because it is rendered as free text and
    ``build_argv`` coerces the text (blank → the request default). The knob
    ``default`` is what an empty editor falls back to, so ``None`` is spelled
    as the empty string. An enum / list is a ``str`` knob here (the combo's
    item data / the csv text); the section keeps the field's own kind.
    """
    kind = field["kind"]
    default = field.get("default")
    gate = field.get("gate")
    if kind == "bool":
        knob_kind, knob_default = "bool", bool(default)
    elif kind in ("int", "float") and default is not None:
        knob_kind, knob_default = kind, default
    elif kind in _LIST_KINDS:
        knob_kind, knob_default = "str", ""
    else:
        knob_kind, knob_default = "str", "" if default is None else str(default)
    return Knob(
        field["dest"],
        section or "stage",
        knob_kind,  # type: ignore[arg-type]
        knob_default,
        enabled_by=gate if gate and gate != field["dest"] else None,
    )


# -- defaults / persistence --------------------------------------------------


def _normalise_seed(dest: str, value: Any) -> Any:
    """``preprocess.toml`` spellings → form values (margins dict → 4-list)."""
    if dest == "resize_crop_margins" and isinstance(value, dict):
        from library.preprocess.resize_preview import normalize_crop_margins

        m = normalize_crop_margins(value)
        return [float(m[s]) for s in ("top", "right", "bottom", "left")]
    if dest == "target_res":
        return [
            int(v) for v in (value if isinstance(value, (list, tuple)) else [value])
        ]
    return value


def seeded_defaults(schema: dict, pp_cfg: dict | None = None) -> dict[str, Any]:
    """``{dest: default}`` for the form: the schema's defaults (argv
    spellings, ``None`` for a required / unset field) with
    ``configs/preprocess.toml`` on top for the dests it names
    (:data:`_PP_SEEDS`). ``correct.no_correct`` seeds from the TOML's
    ``caption_correct_order`` inverted, so the GUI default stays the CLI's
    (no reordering unless the TOML says so)."""
    sid = schema.get("id", "")
    pp = pp_cfg or {}
    out: dict[str, Any] = {f["dest"]: f.get("default") for f in visible_fields(schema)}
    for dest, key in _PP_SEEDS.get(sid, {}).items():
        if dest in out and pp.get(key) is not None:
            out[dest] = _normalise_seed(dest, pp[key])
    if sid == "correct" and "no_correct" in out:
        out["no_correct"] = not bool(pp.get("caption_correct_order", False))
    return out


def persistable_values(
    stage_id: str, values: dict[str, Any], defaults: dict[str, Any]
) -> dict[str, Any]:
    """What ``[variant.stages.<stage_id>]`` keeps: the form's values minus the
    ones at their seeded default (:data:`ALWAYS_PERSIST` excepted) and minus
    ``None`` (TOML has no null). A saved table therefore reads as "what this
    variant changed", like the flat ``[variant]`` keys."""
    keep = ALWAYS_PERSIST.get(stage_id, frozenset())
    out: dict[str, Any] = {}
    for dest, value in values.items():
        if value is None:
            continue
        if dest not in keep and _same(value, defaults.get(dest)):
            continue
        out[dest] = value
    return out


def _same(a: Any, b: Any) -> bool:
    if a in ("", None) and b in ("", None):
        return True  # a blank editor and an unset default both mean "default"
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return list(a) == list(b)
    if isinstance(a, float) or isinstance(b, float):
        try:
            return float(a) == float(b)
        except (TypeError, ValueError):
            return False
    return a == b


def load_stage_values(meta: dict, stage_id: str, defaults: dict[str, Any]):
    """The form's values for a variant: its ``[variant.stages.<stage_id>]``
    over the seeded defaults. For ``masks_sam`` a list of card dicts (the
    saved ``[[variant.stages.masks_sam]]`` rows, or ``None`` when the variant
    has none — the caller seeds the cards then). A pre-0.6.4 card's
    ``prompts`` / ``focus_prompts`` come back as its ``masks`` list."""
    stages = meta.get(STAGES_KEY) if isinstance(meta, dict) else None
    saved = stages.get(stage_id) if isinstance(stages, dict) else None
    if stage_id == "masks_sam":
        if not isinstance(saved, list):
            return None
        from library.config.sam_masks import migrate_card

        return [
            {**defaults, **migrate_card(card)}
            for card in saved
            if isinstance(card, dict)
        ]
    out = dict(defaults)
    if isinstance(saved, dict):
        out.update(saved)
    return out


def merge_stages_into_meta(
    meta: dict,
    stage_values: dict[str, Any],
    defaults: dict[str, dict[str, Any]],
    *,
    include_mask: bool,
) -> dict:
    """Write every stage form into ``meta["stages"]`` (elided per
    :func:`persistable_values`); a stage whose table ends up empty is
    dropped, and so is the ``stages`` key when nothing is left. ``masks_sam``
    only moves when ``include_mask``. Returns ``meta``."""
    stages = meta.get(STAGES_KEY)
    if not isinstance(stages, dict):
        stages = {}
    for sid, values in stage_values.items():
        if sid == "masks_sam":
            if not include_mask:
                continue
            cards = [
                persistable_values(sid, card, defaults.get(sid, {}))
                for card in (values or [])
            ]
            # A card at every default is still a card (its masks are the
            # default's); keep the list even when each row is empty.
            stages[sid] = cards
            continue
        kept = persistable_values(sid, values or {}, defaults.get(sid, {}))
        if kept:
            stages[sid] = kept
        else:
            stages.pop(sid, None)
    if stages:
        meta[STAGES_KEY] = stages
    else:
        meta.pop(STAGES_KEY, None)
    return meta
