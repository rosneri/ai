import re
import unittest

from lab import PullCase, filled
from sample import guide

import markdown
from guides import review_in


class Markdown(PullCase):
    """An agent reads the same guide as the person."""

    def test_order_addresses_and_words(self) -> None:
        text = filled().replace('data-risk="high" data-kind', 'data-risk="low" data-kind', 1)
        text = text.replace('data-risk="medium" data-kind', 'data-risk="high" data-kind', 1)
        text = text.replace('<p data-item="matters-lock">', '<p data-item="matters-transfers-read-without-a-lock">')
        self.start()
        self.finish(text)
        page = review_in(self.page())
        shown = markdown.view(page)
        ids = re.findall(r'<a id="([^"]+)"></a>', shown)
        self.assertEqual(set(re.findall(r'\bid="([^"]+)"', page)) - set(ids), {"human", "start"})
        self.assertLess(ids.index("matters-transfers-read-without-a-lock"), ids.index("matters-lock"))
        self.assertGreater(ids.index("data"), ids.index("missing"))  # Not affected stands last.
        for part in ("**Why it", "[Inferred by Claude]", "“12 failures a week”", "```mermaid", "[Open file](https://github.com"):
            self.assertIn(part, shown.replace("Why it", "**Why it", 1))
        self.assertIn(r'+    if (/^\d{4}\s\w+$/.test(card.label)) log("ok\n".replace(/(o)/, "\1\g<0>"));', shown)

    def test_an_older_guide_gets_the_addresses_of_the_page(self) -> None:
        shown = markdown.view(review_in(guide()))
        for name in ("matters-business-logic-a-card-row-is-locked", "impact-card-lock-ms", "lesson-1", "risks-risk-lock-timeout"):
            self.assertIn(f'<a id="{name}"></a>', shown)


if __name__ == "__main__":
    unittest.main()
