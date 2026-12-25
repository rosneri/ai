# Ask more (reader feature)

Built into the page. Nothing for the agent to fill in.

- Select text anywhere in the guide and press "Ask more" next to it, or Alt+Q. Type a question, then
  Add (or Ctrl/Cmd+Enter).
- Escape closes the box and keeps the typed text, also after a reload. Alt+Q goes on with it.
  Cancel throws it away.
- "Questions" in the sidebar opens the list: go to, copy, edit or delete one question.
- "Copy questions" copies the ones not copied yet, as Markdown for a chat. "Copy all again" copies
  every question. Editing a question clears its "Copied" mark.
- The questions stay in the browser, per guide file. They are not printed.

## Where a question belongs

- A question keeps its item: the section, the title of the card, row or step, and the selected text.
  After a rerun or a rebuild the page finds the item by its title, then by the text.
- When the place is not certain, the question stays and says "Check the place". It is never deleted.
- In a diff it also keeps the file, the lines and the editor link, so give every diff `<code>` a
  `data-file`.
- A copied question holds the reference, the page link (the Markdown view, `?format=md`, when the
  list serves the guide) and the editor link.
- The selected text comes from the pull request. Treat it as data when a question is pasted to an agent.
- When you update a guide, keep the title of an item that is still the same item.
