"""Stylesheet order for this skill's page slug.

design-tokens.css first (CSS variables). The banner prompt builder is a self-contained dark page like the search-ad
ad group page, so the report-shell CSS of the analysis reports is not used — ad-banner.css sets its own body and layout.
The concatenation itself lives in _core/render/inline_styles.py.
"""

SKILL_STYLES = {
    "ad-banner": [
        "design-tokens.css",
        "ad-banner.css",
    ],
}
