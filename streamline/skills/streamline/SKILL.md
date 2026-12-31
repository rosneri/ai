---
name: streamline
description: "Finds special cases, duplicates and drift from the normal way in a feature, flow, screen or plan, and reshapes them into one rule. Use for: streamline, simplify, unify, what's a special case."
---

# Streamline

Most things in a system work one way. Some don't: a case with its own path, a second copy, a silent
default, a step that skips a rule everybody else follows. This skill finds those, decides which ones
deserve to stay, and turns the rest into **one way that everything follows**.

The test of the result: adding the next one (a service, a role, a screen, a country) means **one new
entry**, not a new branch in several places.

## 1. Say what the normal way is

- Name the thing in one sentence and list **every member** of it: all the services, all the ways in,
  all the screens, all the jobs. A member you forgot is usually the special case.
- Write the normal way as one sentence: "a job asks the services in an order we set, and moves on
  when one fails". Take it from what most members do, not from what the docs or the plan claim.
- If there is no majority, say so. Then the first decision is which way should be the normal one.

## 2. Hunt for what doesn't follow it

Go through every member and ask each question. Read the code or the real data for each answer.

| Ask                                       | It often looks like                                             |
| ----------------------------------------- | --------------------------------------------------------------- |
| Who gets a different path?                | `if (x === "deezer")`, a role, a country, "except for…"         |
| Who is left out?                          | an early return, a filter, people who joined later              |
| How many ways in are there?               | a job, a button and an event that do the same thing differently |
| What happens on failure?                  | one member switches or tries again, another stops everything    |
| What is assumed when nothing is said?     | a silent default from the time there was only one               |
| Where is the same list written again?     | labels, allowed addresses, options in a screen                  |
| Where does each keep its data?            | one in the main record, another in a job's notes                |
| What is unused, or temporary with no end? | code for a source that is switched off                          |
| What does one word mean twice?            | "switch" that replaces in one place and adds in another         |
| Which numbers differ for no reason?       | another limit, wait or batch size for the same work             |

Look at **the plan too**, not only at what exists. New special cases are cheapest to remove there:
"first for these, later for those", "only until", "we'll handle that one by hand".

## 3. Check each one, then sort it

For each finding write: what differs, where (file or screen), **whom it costs and how many**, and
why it is so. The history or the decision record often says why. Something you didn't confirm is
marked as a guess, or left out.

- **Fix:** people lose something because of it.
- **Tidy:** nobody notices today, and it will trip the next change.
- **Leave:** it is on purpose, and the reason still holds.

These usually stay:

- the law, money, safety or a contract demands it
- the outside world really works differently there, such as a limit or a missing ability
- the two only look alike, and will change for different reasons
- one way for both would be harder to understand than the two

"Leave" is not the end. The case can often follow the same rule with its difference **written down
as a value**: a service that gives only links is still an entry in the list, one that says "links".
When the person asks to include the ones left out, look for that.

## 4. Design one of each

- **One list.** Every member is an entry that says what it can do, its order, and on or off. All
  others read this list and never keep their own.
- **One way in.** The job, the button and the event call the same action.
- **One loop.** The same steps for every member. A failure of one never stops the rest.
- **One place.** The same kind of data is kept together, whoever it came from.
- **One meaning for each word**, in code, on screen and in how we talk about it.

A difference becomes **a value in the entry, not a branch in the code**. If an entry needs more than
a few settings that only it uses, it isn't a member: take it out and say so.

Don't build for members that nobody plans to add. Removing a special case beats making it general.

Then write how each finding ends in the new design. One that has no place in it means that the
design isn't done.

## 5. Order the work

1. What helps people now and depends on nothing.
2. The one list and the one way in, with no change in what anybody sees.
3. Move the members over, one by one.
4. Delete the old way. The work isn't done while both exist.

Each step is small, works on its own and can be undone. When data changes shape, first release what
can **read** the new shape and only later what **writes** it, so that going back stays safe.
Before a step, count what it will touch. After it, count again.

Changes of behavior, cost, deletion or access are the owner's choice. Ask once, for the whole
design, not at every step.

## 6. Show it

Short, in plain words, with the most costly first:

1. the normal way, in one sentence
2. the findings in the three groups, numbered, each with whom it costs
3. the design as "one of each"
4. the order of work, and what it costs us (more requests, a slower job, a risk)
5. one question, with your recommendation

Numbers let the person answer "including 8 and 9". No file names, unless they read code.

## 7. Finish

- Go through step 2 again on the result. What is left is on the "leave" list, with its reason.
- Leave a test that holds for **every** entry in the list, so that the next one can't become special
  quietly.
- Update the diagram, the docs and the notes that describe the old way.
- Say what became simpler as a count: from three ways in to one, from four lists to one.

## Example: a music library fed by several services

- **Normal way:** a job asks the services in an order we set, and moves on when one fails.
- **Fix:** artists who joined were never checked for new releases. Two of the three ways in asked
  only one service. When one service failed, track matching stopped for all.
- **Tidy:** one service's page was kept in the job's notes. "No service named" meant Spotify. The
  list of services was repeated in several places.
- **Left at first:** samples from one service only, and links from YouTube only by hand. Asked to
  include them, both became entries: "samples, asked for when opened" and "links only".
- **Design:** one list of services with what each gives, one refresh action, one loop that adds what
  is missing, one place for artist pages.
