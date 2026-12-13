"""architecture.md Shared code: a job's description is plain text with the ad's own words and paragraphs
(BaseSource._clean_description, base.py). No network."""
import pytest

from discovery.base import BaseSource


@pytest.mark.parametrize("html, text", [
    ("<p><strong>A</strong> b.</p><p>C.</p>", "A b.\n\nC."),
    ("<p>This is an <em>hourly</em> role, see <a href='x'>our site</a>.</p>", "This is an hourly role, see our site."),
    ("<h2>Role</h2><ul><li>One <b>bold</b></li><li>Two</li></ul>", "Role\n\nOne bold\nTwo"),
    ("<div>Line one<br>Line two</div>", "Line one\nLine two"),
    ("<p>A</p>\n\n<p>B</p>", "A\n\nB"),
])
def test_a_word_in_bold_or_in_a_link_stays_in_its_sentence(html, text):
    assert BaseSource._clean_description(html) == text
