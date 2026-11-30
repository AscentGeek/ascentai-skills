"""Stylesheet order for this skill's page slug.

design-tokens.css first (CSS variables). The storyboard page is a self-contained page like the ad-banner page,
so the report-shell CSS of the analysis reports is not used. The concatenation lives in _core/render/inline_styles.py.
"""

SKILL_STYLES = {
    "ad-storyboard": [
        "design-tokens.css",
        "ad-storyboard.css",
    ],
}
