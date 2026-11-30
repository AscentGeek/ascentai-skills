"""Stylesheet order for this skill's page slug.

design-tokens.css first (CSS variables). The ad group page is a self-contained dark page, so the report-shell
CSS of the analysis reports (sidebar · cover · overlay) is not used — search-ad.css sets its own body and layout.
The concatenation itself lives in _core/render/inline_styles.py.
"""

SKILL_STYLES = {
    "search-ad": [
        "design-tokens.css",
        "search-ad.css",
    ],
}
