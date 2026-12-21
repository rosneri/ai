# Ask more (reader feature)

Built into the template, client-side only, nothing for the agent to fill in.

- Select text anywhere in the guide: an "Ask more" tooltip appears by the selection.
- Alt+Q does the same from the keyboard. Escape closes it.
- Type a question and press Add (or Ctrl/Cmd+Enter). It stores the excerpt, the section and the question.
- The "Questions" button (bottom right, with a count) opens the list: edit, delete, "Copy questions".
- "Copy questions" puts clean markdown on the clipboard, ready for a chat or PR comment.
- Questions persist in localStorage per guide file. The UI is hidden in print.

## References

- Each question stores where it was asked: section, item title, an anchor id, the excerpt.
- Inside a diff or snippet it also stores the file path, line numbers and the editor link.
- The panel shows the reference, a "Go to" button (scrolls, selects the text, flashes it) and an editor link.
- "Copy questions" writes the reference, the page link and the editor link for every question.
- Card anchors are `item-N` ids set by the page, so give every diff `<code>` a `data-file`.
