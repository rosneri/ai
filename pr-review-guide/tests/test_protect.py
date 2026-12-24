import re
import time
import unittest

from sample import guide

from guides import review_in  # noqa: E402  (sample puts the skill on the path)
from protect import hide_secrets, protect, show_code_as_text  # noqa: E402


class PageCode(unittest.TestCase):
    def test_a_normal_guide_does_not_change(self) -> None:
        review = review_in(guide())
        self.assertEqual(protect(review), (review, []))

    def test_what_a_guide_needs_stays(self) -> None:
        for text in (
            '<a class="btn" href="vscode://file/Users/me/a%20b.ts:4">x</a>',
            '<a href="guide-api-2.html#risks">x</a>',
            '<a href="https://github.com/acme/api/pull/7#discussion_r1">x</a>',
            '<b\n  style="width: 7%">x</b>',
            '<div data-node="A" hidden></div><br/><hr />',
            '<svg viewBox="0 0 9 9"><path d="M0 0L9 9" stroke="red" marker-end="url(#a)"/></svg>',
            '<img alt="a" src="data:image/png;base64,iVBORw0KGgo=">',
            "a < b && c <= d, <- <3",
            "<!-- a note -->",
            '<p title="a > b">x</p>',
        ):
            with self.subTest(text=text):
                self.assertEqual(show_code_as_text(text), (text, 0))

    def test_everything_else_becomes_text(self) -> None:
        for text in (
            "<script>x</script>",
            "<ScRiPt/x>",
            "<img src=x onerror=x>",
            "<svg/onload=x>",
            '<a href="java&#x73;cript:x">',
            '<a href="java\tscript:x">',
            '<a href=" javascript:x">',
            '<a href="data:text/html,x">',
            '<p style="background:URL(//evil)">',
            '<p style="position:fixed">',
            "<!--><b>x</b>-->",
            "<!-- a --!><script>x</script>-->",
            "<!doctype html>",
            "<?xml ?>",
            "<p a=`x`onclick=x>",
            '<p title="a>b" onclick="x">',
            "<main>",
            "</main>",
            '<button type="submit">',
            '<rect fill="url(https://evil)"/>',
            "<script",
        ):
            with self.subTest(text=text):
                safe = show_code_as_text(text)[0]
                self.assertTrue(safe.startswith("&lt;"), safe)
                self.assertIsNone(re.search(r"<(?!/?b>)", safe), safe)
                self.assertEqual(safe.replace("&lt;", "<"), text)

    def test_long_text_is_quick(self) -> None:
        started = time.monotonic()
        for text in ("a.b-" * 20000, "<!--" * 5000 + "-->", '<a "' * 10000, "password" * 10000):
            hide_secrets(show_code_as_text(text)[0])
        self.assertLess(time.monotonic() - started, 5)

    def test_doing_it_twice_changes_nothing_more(self) -> None:
        review = review_in(guide().replace("Transfers fail", "<script>x</script> api_key: 'abcd1234efgh5678ijkl'"))
        once, found = protect(review)
        self.assertEqual(len(found), 2)
        self.assertEqual(protect(once), (once, []))


class Secrets(unittest.TestCase):
    def test_likely_secrets_are_hidden(self) -> None:
        for text, kind in {
            'token = "ghp_' + "a1B2" * 9 + '"': "GitHub token",
            "AKIA" + "ABCD1234" * 2: "AWS key",
            "sk-ant-api03-" + "a1B2" * 8: "Anthropic key",
            "-----BEGIN RSA PRIVATE KEY-----\n+MIIE\n+abc\n-----END RSA PRIVATE KEY-----": "private key",
            "postgres" + "://app:pa55word@db:5432/x": "password in an address",
            "password: &quot;hunter2hunter&quot;": "password",
            'password: "Summer2024!"': "password",
            "+DB_PASSWORD=s3cretvalue": "password",
            'secret: "550e8400-e29b-41d4-a716-446655440000"': "key",
            '{"api_key": "abcd1234efgh5678ijkl"}': "key",
        }.items():
            with self.subTest(text=text):
                hidden, kinds = hide_secrets(text)
                self.assertEqual(kinds, [kind])
                self.assertIn(f"[hidden: {kind}]", hidden)
                self.assertEqual(hide_secrets(hidden), (hidden, []))

    def test_ordinary_code_is_not_hidden(self) -> None:
        for text in (
            'password = "${DB_PASSWORD}"',
            "password: string;",
            "PASSWORD_KEY=process.env.PASSWORD",
            'const passwordField = "password-input";',
            "if (token === expected) return",
            'apiKey: "your-api-key-goes-here-1"',
            "CARD_LOCK_MS=5000",
            "7bdf649c1a2b3c4d5e6f708192a3b4c5d6e7f809",
            "https://github.com/acme/api/pull/7",
            'password: "changeme"',
            '"password": "string"',
            "confirmPassword: 'Bevestigen'",
            "password: 'error.password.required2'",
            "accessKey: 'user.v2.settings.page'",
            'token: "design-token-color-primary-500"',
        ):
            with self.subTest(text=text):
                self.assertEqual(hide_secrets(text), (text, []))


if __name__ == "__main__":
    unittest.main()
