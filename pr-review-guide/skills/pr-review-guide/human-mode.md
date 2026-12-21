# Human mode

The page has two modes. **Human** teaches the PR. **Detailed** is the close-reading
guide (TL;DR, impact, diffs, files). Default open: Human, Lesson path.

Human mode has three paths. Fill all three.

## Shared rules

- The reader does not know the product or the implementation. Lay foundations first.
- Each path is 4–6 `<section class="step">` blocks, shown one at a time.
- The step pane has a fixed height, so Back and Next stay in place. Overflow scrolls inside the pane.
- Left and Right arrow keys move to the previous or next step. In Detailed they move to the previous or next section.
- On the last Lesson step, Next and the Right arrow open the first Story step.
- On the last Story step, Next and the Right arrow open the first Technical step.
- On the first Technical step, Back and the Left arrow open the last Story step.
- On the first Story step, Back and the Left arrow open the last Lesson step.
- Each step: `<h2>` title, 2–5 short bullets, **one visual** (Mermaid or `.mini`).
- First steps use plain names: account, wallet, request, job. No unexplained
  function, table, or class names.
- A code name may appear after the picture that explains it, with one plain sentence.
- The last step says what to look at and that Detailed has the diffs and files.
- Every claim is verified. A later-phase flow is dashed and labeled.
- STE bullets ([writing-style.md](writing-style.md)). One idea per step.

Format:

```
<section class="step" id="lesson-1">
  <h2>1. The pieces</h2>
  <ul class="pts"><li>Plain bullet.</li></ul>
  <figure class="viz"><pre class="mermaid">...</pre><figcaption>what it shows</figcaption></figure>
</section>
```

## Lesson path (`{{LESSON}}`, ids `lesson-1` …)

1. **The pieces.** The parts a new reader must know, with a picture.
2. **What happens today.** The current behavior, before this PR.
3. **What this PR is.** Scope: what it adds, what it does not add yet.
4. **The new rules.** One picture per rule this PR introduces. At most 3 rules;
   extra rules get their own later step if needed.
5. **Where to look.** The 2–3 places that deserve attention, still in plain words.

## Story path (`{{STORY}}`, ids `story-1` …)

Follow **one** verified case from the ticket, the PR, or a real caller.

1. **The case.** Who or what starts, and the starting state. Picture.
2. **The outcome.** What should be true at the end. Before / after picture.
3. **This PR's job in that story.** What this change does, and what it leaves for later.
4. **The risky moment.** One failure the reviewer must understand. Picture.
5. **The code for that moment.** Name the file and the check, still in plain words.

If there is no user-facing story, say so in step 1 and follow the one verified
system flow the PR changes. Do not invent a user.

## Technical path (`{{TECHNICAL}}`, ids `technical-1` …)

Read this after Lesson and Story. The reader now knows the plain names.
Each step still starts with a plain sentence. Then name the file and the
function. Add one short code note and a file link. Do not paste the full diff.

1. **The files.** What each changed source file does, in plain words.
2. **The decision.** The check or branch the reviewer must understand.
3. **The write.** What the code stores, and in what order.
4. **The risky code.** The one failure that the named code can cause.
5. **Open Detailed.** The 2–3 files to read, and that Detailed has the diffs.

Use 4–6 steps. Split a step when one picture cannot hold the idea.
A later-phase call stays dashed and labeled.

## Additive rerun

On an incremental update ([update.md](update.md)), change a Lesson, Story, or
Technical step only when the new commits change that step's facts. Keep the
other steps. If the existing guide has no steps, leave Human empty unless the
user asks to redo from scratch. Refresh adds the empty shell only. A guide
with Lesson and Story and no Technical steps stays without that path until
the user asks to add it.
