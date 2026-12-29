---
name: install-proof-recipe
description: Set proof-recipe up for a web project and record its first proof, a page that shows a user flow working. Use when asked to install, add or set up proof-recipe or "prove it" video proofs, or to show a proof as an artifact.
---

# Set up proof-recipe and make a first proof

proof-recipe records a user flow in a real browser and makes one page of it: the recording, the steps and the checks.
The page can also be made as one self-contained file for a claude.ai artifact (`proof-recipe artifact`, in "Hand over").
At the end of this the person has a proof of their own app open, and knows the one command that makes another.

## 1. Look first

Read, and change nothing yet:

- How the app starts, its local address, its sign-in page and its roles.
- The package manager (its lockfile), and whether Playwright is there already and in which version (1.59 or later).
- Which test accounts there are, and a deployment that isn't production. Never prove against production with real
  people's data.

**Where the proofs live.** In the repo, in `proof/`, unless the person or the project says otherwise. Some teams want no
proof material in the product repo: then make a folder beside it with a `package.json` of its own (`npm init -y`) and do
the rest there. Either way runs, kept sign-ins and passwords never go into git.

## 2. Install

In the folder with the `package.json`:

```sh
npm install -D github:rosneri/proof-recipe @playwright/test
npx playwright install chromium
npx proof-recipe init --url http://localhost:3000
```

- pnpm, yarn and bun take the copy that is built already: `pnpm add -D github:rosneri/proof-recipe#release @playwright/test`.
- A browser that is there already works too: set `PROOF_CHROMIUM` to its path.
- `init --dry-run` lists what it changes: a config, a first flow, a `.gitignore` in the proof folder and a `prove`
  script. It touches nothing else. `init e2e/proof` puts it in another folder.

Start the app and run `npm run prove`. The first flow opens the front page and checks that it has a title: when it is
proved, the installation works. When it says that what answers at the address runs in another repo, another app has that
port: start yours at a free one, and change the address in the config. Exit codes: `1` a proof failed, `2` something is typed or set wrong, `3` a secret was
found, `4` no browser, `5` the app doesn't answer.

## 3. Sign people in

Skip this when the flow needs no account. In `proof/proof.config.ts` there is an example under `signedIn`: one entry for
each role, that fills in the app's own sign-in page.

- Read the account and the password from the environment (`PROOF_MEMBER_EMAIL`, `PROOF_MEMBER_PASSWORD`), never from a
  file that git has.
- End it when the app shows that it worked: `await page.waitForURL("**/home")`.
- The tool keeps the sign-in for an hour, and signs in again when it has run out.

Put what nobody may see (keys, balances, other people's details) in `mask`, in the config's `use`.

## 4. The first real proof

1. Take one goal of a person: the one they asked for, or the most important one. Write it in
   `proof/flows/<name>.proof.ts` and delete `first.proof.ts`.
2. `docs/agent-instructions.md` in the package has the form, with an example: `node_modules/proof-recipe/docs/`. A step
   is what a person does and a check is what they see. Find things by role and label.
3. What can't be shown on the web (push, camera, a real payment) is stubbed or left out, and named with
   `proof.notCovered("…")`. Payment providers have a test mode.
4. `npm run prove -- <name>`. When it fails, read the reason: fix the flow when the flow is wrong, and tell the person
   when the app is.
5. Make one check wrong on purpose and run again: it has to fail, and say why. Put it back.

## 5. Hand over

- Open `proof/out/<run>/index.html`, and read "What the file carries". When it says "Not safe to send", mask what was
  found and record again.
- To show a proof as a claude.ai artifact, or to hand it to anything that takes one HTML file:
  `npx proof-recipe artifact <run folder>` writes `artifact.html` with the recordings inside it (base64). Publish that
  file as it is, private, and give the link. `--flow <name>` takes one proof when the page is over an artifact's 16 MB.
- Paste `node_modules/proof-recipe/docs/agent-instructions.md` into the project's `AGENTS.md` or `CLAUDE.md`, so that
  later sessions know how to prove something.
- Tell the person where the proofs are, the command, the variables to set, and what is stubbed or left out. Reply from
  the run's `summary.md`, never from memory of the run.
- `git status` shows only what you meant to add: no `out/`, no `.auth/`, no passwords.

## Only when it is wanted: what the server did

With a trail, each step also lists what the server did in it. Copy `examples/trail-fake.ts` from the package into the proof folder to see
what that looks like, then read "The server lane" in `node_modules/proof-recipe/docs/reference.md`.
