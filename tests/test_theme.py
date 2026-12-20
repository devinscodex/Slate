import theme


def test_get_palette_returns_light_and_dark():
    assert theme.get_palette("dark") == theme.DARK
    assert theme.get_palette("gruvbox_light") == theme.LIGHT


def test_get_palette_falls_back_to_default_for_unknown_name():
    assert theme.get_palette("not-a-real-theme") == theme.THEMES[theme.DEFAULT_THEME]


def test_default_theme_is_basic_dark():
    assert theme.DEFAULT_THEME == "dark"


def test_all_themes_have_the_same_keys():
    keys = set(theme.LIGHT.keys())
    for name, palette in theme.THEMES.items():
        assert set(palette.keys()) == keys, name


def test_dark_and_light_backgrounds_are_actually_different():
    assert theme.LIGHT["bg"] != theme.DARK["bg"]
    assert theme.LIGHT["canvas_bg"] != theme.DARK["canvas_bg"]


def test_every_theme_label_maps_to_a_real_theme():
    for label, name in theme.THEME_LABELS.items():
        assert name in theme.THEMES, label


def test_roster_is_flexoki_dark_and_gruvbox_light_only():
    """Two themes: Flexoki Dark (default) and Gruvbox Light."""
    assert set(theme.THEMES.keys()) == {"dark", "gruvbox_light"}
    assert theme.THEME_LABELS == {"Flexoki Dark": "dark", "Gruvbox Light": "gruvbox_light"}
    assert theme.DEFAULT_THEME == "dark"


def test_standard_light_dark_carry_flexokis_real_values():
    """Standard's light/dark modes carry Flexoki's actual published
    values (stephango.com/flexoki), not just colors "inspired by" it.
    fg is unchanged and still exactly on spec; dark's bg/button_bg are
    the one other deliberate exception besides accent -- see
    test_standard_dark_is_lightened_off_spec below for why. Internal
    keys stay "light"/"dark" even after the display label became
    "Flexoki Light"/"Flexoki Dark" -- the values were always Flexoki's,
    only the label changed.

    light bg/button_bg and dark fg are the stock stephango.com
    paper/base-50/base-200 values."""
    assert theme.THEMES["dark"]["fg"] == "#cecdc3"  # base-200, Flexoki's dark text
    assert theme.THEMES["gruvbox_light"]["bg"] == "#f2e5bc"  # light0 soft
    assert theme.THEMES["gruvbox_light"]["button_bg"] == "#ebdbb2"  # light1
    assert theme.THEMES["gruvbox_light"]["fg"] == "#3c3836"  # dark1


def test_standard_dark_reverted_to_real_flexoki_spec_2026_07_30():
    """REVERSAL of an earlier lightening this test used to guard (that
    entry's original reasoning kept below, for the record -- it isn't
    wrong about what happened, just no longer current). The original
    lightening was deliberate contrast-vs-Inkbone insurance; Inkbone is
    long retired and nothing in the current roster needs Standard/
    Flexoki Dark pushed off its own spec anymore, so it's back on it,
    to better represent Flexoki's dark theme as it appears elsewhere.

    Original reasoning (for history): Flexoki's real bg (#1c1b1a) IS
    numerically lighter than Inkbone Dark's bg (#0e0c0a) but didn't read
    as different enough on screen, so it got lightened further, off
    spec, on purpose. That's the deviation this test now confirms is
    UNDONE."""
    assert theme.THEMES["dark"]["bg"] == "#1c1b1a"  # real Flexoki base-950
    assert theme.THEMES["dark"]["button_bg"] == "#282726"  # real Flexoki base-900
    assert theme.THEMES["dark"]["entry_bg"] == "#100f0f"  # real Flexoki black, never drifted


def test_standard_uses_real_flexoki_teal_not_the_shared_house_green():
    """Standard's accent went through a teal experiment for webUI parity
    (changing Kepano's accent from blue to dark teal), briefly reverted
    to Flexoki's published blue, then landed for real as teal once
    theme_data/*.json was synced against the current webUI/devs-themes
    values: #24837B light / #3AA99F dark -- still Flexoki's own
    published palette (its cyan swatch, --color-cyan), just not the one
    originally picked as the interactive accent. This test's job is just
    guarding against the shared house green this test has guarded
    against from the start, not blue vs. teal."""
    assert theme.THEMES["dark"]["select_bg"] == "#3aa99f"
    assert theme.THEMES["dark"]["highlight_bg"] == "#3aa99f"
    assert theme.THEMES["gruvbox_light"]["select_bg"] == "#6c782e"
    assert theme.THEMES["gruvbox_light"]["highlight_bg"] == "#6c782e"


def test_every_theme_accent_is_minimal_pure_accent_lives_in_selection_roles_only():
    """This rule originated as an Inkbone-specific constraint (minimal
    green, pure accent only, must not color tabs or chrome) and was
    later generalized when Inkbone retired -- it's a house-wide design
    constraint every family (Flexoki, Bonepaper, Slate) actually
    follows, not a property unique to the retired theme: accent lives
    only in the genuine "selection" roles, select_bg (Listbox/Entry)
    and highlight_bg (text-selection highlight), never menubar/toolbar/
    tabstrip."""
    for name, colors in theme.THEMES.items():
        assert colors["select_bg"] not in (
            colors["menubar_bg"], colors["toolbar_bg"], colors["tabstrip_bg"]
        ), name


def test_named_theme_palettes_are_real_and_distinct():
    """Flexoki/Bonepaper/Slate -- confirm each is actually a distinct
    palette (not accidentally aliased to each other) and that is_dark
    matches the palette's own name.

    Checks (bg, select_bg) pairs rather than bg alone: this originally
    guarded Boneink Dark deliberately sharing Inkbone Dark's exact bg
    (#0e0c0a, real "night noir" bones on purpose). Both Inkbone and
    (after the later Boneink+Inkrain merge, then the Inkrain->Bonepaper
    rename) that exact bg value are gone now, but the pair-check is kept
    rather than reverted to a stricter bg-only check, since it's a
    strict superset (still catches a genuine copy-paste accident:
    identical bg AND identical accent) and stays correct if a future
    theme ever deliberately shares bones again."""
    assert theme.THEMES["dark"]["is_dark"] is True
    assert theme.THEMES["gruvbox_light"]["is_dark"] is False

    all_pairs = [(p["bg"], p["select_bg"]) for p in theme.THEMES.values()]
    assert len(all_pairs) == len(set(all_pairs))  # every theme is genuinely distinguishable


def test_no_dark_theme_has_brown_tones():
    """This rule was originally Inkbone-specific, a correction after an
    early chrome attempt used a warm tan/sepia (#a8916a) that read as
    too "brown" for a dark noir look, with brown tones reserved for
    light mode instead. Generalized when Inkbone retired -- this is a
    house-wide rule (brown/sepia belongs in light themes only), not a
    property unique to the one retired theme it was first stated
    against. Every dark theme's colors must be a grayscale/near-neutral
    or its own accent -- never a brown/tan hue. Cheap check: brown/tan
    hues have R > G > B with a real gap (not true of grayscale, where
    R=G=B, nor of a green/moss/jade accent)."""
    for name, colors in theme.THEMES.items():
        if not colors["is_dark"]:
            continue
        for key, hexval in colors.items():
            if key == "is_dark" or not isinstance(hexval, str) or not hexval.startswith("#"):
                continue
            r, g, b = int(hexval[1:3], 16), int(hexval[3:5], 16), int(hexval[5:7], 16)
            is_brownish = r > g > b and (r - b) > 25
            assert not is_brownish, f"{name}.{key}={hexval} reads as a brown/tan tone, not allowed in a dark theme"


def test_every_theme_has_a_real_second_accent_distinct_from_the_primary():
    """Slate previously felt like it had fewer colors than the webUI and
    Obsidian versions -- traced to select_bg == highlight_bg in 3 of 4
    families (only Martin already had two distinct greens). accent2 is
    a genuine second color per family, used for search-match emphasis
    (see _draw_search_highlights_for_page in slate.py) -- every family's
    own comment in theme.py documents where its specific value came
    from (never invented).

    Widened further: the first accent2 pass for Martin reused
    highlight_bg's own value outright (distinct from select_bg, but now
    IDENTICAL to highlight_bg -- just relocated the duplicate instead
    of removing it). accent2 must be pairwise distinct from BOTH other
    accent roles, not just select_bg.

    select_bg == highlight_bg still holds for Bonepaper/Standard/Slate
    (only Martin ever had two distinct greens) -- deliberately NOT
    changed here. That pairing is a documented, already-shipped design
    choice for those 3 families (theme.py's own history: "carries
    through selection highlight/checked-toggle-fill/TOC-highlight
    everywhere this theme is active, not a one-off") and highlight_bg
    also drives live text-selection + saved-PDF-highlight-annotation
    color, tested behavior this pass isn't touching. Whether "no repeat
    colors" also means reversing THAT pairing is a real open question,
    not a call to make silently here."""
    for name, colors in theme.THEMES.items():
        assert "accent2" in colors, name
        assert colors["select_bg"] != colors["accent2"], f"{name}: select_bg == accent2"
        assert colors["highlight_bg"] != colors["accent2"], f"{name}: highlight_bg == accent2"


def test_chrome_cascade_is_a_real_three_step_gradient():
    """The menu bar cascades down in color from window bar to tabs to
    toolbar for an aesthetic gradient effect. tabstrip_bg/toolbar_bg are
    each family's own authored bg2/bg3 (real values pulled from webUI's
    own CSS, not a generic computed lerp) -- a family whose identity is
    "true black, color reserved for the accent" (bonepaper dark)
    authors a near-invisible step here on purpose, so this test checks
    the cascade actually READS the authored values (not a stale
    computed fallback), plus a real perceptual guard that catches a
    theme accidentally shipping a technically-distinct but visually-
    identical step."""
    for name, colors in theme.THEMES.items():
        assert colors["menubar_bg"] == colors["bg"], name
        assert colors["tabstrip_bg"] == colors["bg2"], name
        assert colors["toolbar_bg"] == colors["bg3"], name

        def rgb_distance(hex_a, hex_b):
            a, b = theme._hex_to_rgb(hex_a), theme._hex_to_rgb(hex_b)
            return sum(abs(x - y) for x, y in zip(a, b))

        assert rgb_distance(colors["menubar_bg"], colors["tabstrip_bg"]) >= 10, name
        assert rgb_distance(colors["tabstrip_bg"], colors["toolbar_bg"]) >= 10, name


def test_midpoint_computes_a_real_rgb_average():
    assert theme._midpoint("#000000", "#ffffff") == "#7f7f7f"
    assert theme._midpoint("#102030", "#102030") == "#102030"


def test_lerp_toward_fg_computes_a_real_fractional_step():
    assert theme._lerp_toward_fg("#000000", "#ffffff", 0.0) == "#000000"
    assert theme._lerp_toward_fg("#000000", "#ffffff", 1.0) == "#ffffff"
    assert theme._lerp_toward_fg("#000000", "#ffffff", 0.5) == "#808080"


def test_dark_matches_the_real_flexoki_dark_palette():
    dark = theme.THEMES["dark"]
    assert dark["bg"] == "#1c1b1a"  # base-950
    assert dark["button_bg"] == "#282726"  # base-900
    assert dark["entry_bg"] == "#100f0f"
    assert dark["fg"] == "#cecdc3"  # base-200
    assert dark["muted_fg"] == "#878580"
    assert dark["select_bg"] == "#3aa99f"
    assert dark["accent2"] == "#8b7ec8"
