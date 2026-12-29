"""Stylesheet order for this skill's report slug.

design-tokens.css first (CSS variables). The skill's own sheet comes last so it can
adjust the shared card and tab styles. The concatenation itself lives in
_core/render/inline_styles.py.
"""

SKILL_STYLES = {
    "global-market": [
        "design-tokens.css",
        "report-shell.css",
        "audience-shared.css",
        "report-components.css",
        "customer-analysis.css",
        "overlay.css",
        "global-market.css",
    ],
}
