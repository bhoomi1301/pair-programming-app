from typing import Dict, Any
import re

class AutocompleteService:
    def __init__(self):
        # Mapping last keyword to snippet templates
        self.snippets = {
            "python": {
                "def": ["def {}(self):\n    pass"],
                "for": ["for {} in {}:\n    ", "for {} in range({}):\n    "],
                "if": ["if {}:\n    "],
                "while": ["while {}:\n    "],
                "import": ["import {}", "from {} import {}"],
                "class": ["class {}:\n    def __init__(self):\n        "],
                "return": ["return {}"],
                "try": ["try:\n    {}\nexcept Exception as e:\n    "],
                "with": ["with open('{}', 'r') as f:\n    "],
            },
            "javascript": {
                "function": ["function {}({}) {{\n    "],
                "for": ["for (let {} in {}) {{\n    "],
                "if": ["if ({}) {{\n    "],
                "const": ["const {} = {};"],
                "class": ["class {} {{\n    "],
                "return": ["return {};"],
                "try": ["try {{\n    {}\n}} catch (e) {{\n    "],
            }
        }

    async def get_suggestion(
        self, code: str, cursor_position: int, language: str = "python"
    ) -> Dict[str, Any]:

        language = language.lower()
        if language not in self.snippets:
            language = "python"

        # Ensure cursor_position is valid
        cursor_position = max(0, min(cursor_position, len(code)))
        code_up_to_cursor = code[:cursor_position]

        # Get the current line
        lines = code_up_to_cursor.split("\n")
        current_line = lines[-1].strip() if lines else ""

        # Extract the last word typed
        match = re.search(r"(\w+)$", current_line)
        last_word = match.group(1) if match else ""

        # Find snippet candidates matching the last word or partial keyword
        candidates = []
        for keyword, templates in self.snippets[language].items():
            if keyword.startswith(last_word.lower()):
                candidates.extend(templates)

        # Fallback if no match
        if not candidates:
            candidates = ["pass"]

        # Fill placeholders with last_word safely
        suggestions = [self._safe_format(snippet, last_word) for snippet in candidates]

        # Limit to top 3 suggestions
        suggestions = suggestions[:3]

        return {
            "suggestions": suggestions,
            "language": language,
            "complete": all("{}" not in s for s in suggestions)
        }

    def _safe_format(self, template: str, *args) -> str:
        """Safely format a snippet template with the provided arguments."""
        try:
            placeholders = template.count("{}")
            filled_args = args * placeholders if args else tuple("" for _ in range(placeholders))
            return template.format(*filled_args)
        except Exception:
            return template

autocomplete_service = AutocompleteService()
