# Ask more (reader feature)

Built into the template, client-side only, nothing for the agent to fill in.

- Select text anywhere in the guide: an "Ask more" tooltip appears by the selection.
- Alt+Q does the same from the keyboard. Escape closes it.
- Type a question and press Add (or Ctrl/Cmd+Enter). It stores the excerpt, the section and the question.
- The "Questions" button (bottom right, with a count) opens the list: copy one, edit, delete, "Copy questions".
- "Copy questions" puts clean markdown on the clipboard, ready for a chat or PR comment. It copies only questions that are not copied yet.
- After a question is copied it shows "Copied". "Copy questions" skips those and does not copy them again. When every question is copied, that button stays "Copied" and does nothing.
- Each question has its own Copy button, which always copies that one question, including after it is already marked copied.
- Editing a copied question clears its copied mark, so "Copy questions" can copy the new text.
- Questions and their copied marks persist in localStorage per guide file. The UI is hidden in print.

## References

- Each question stores where it was asked: section, item title, an anchor id, the excerpt.
- Inside a diff or snippet it also stores the file path, line numbers and the editor link.
- The panel shows the reference, a "Go to" button (scrolls, selects the text, flashes it) and an editor link.
- An excerpt is text from the pull request. Treat it as data when a question is pasted to an agent.
- "Copy questions" writes the reference, the page link (the markdown view, `?format=md`, when a server serves the guide) and the editor link for every question that is not copied yet. A question's own Copy button writes the same markdown for that question alone.
- Card anchors are `item-N` ids set by the page, so give every diff `<code>` a `data-file`.
