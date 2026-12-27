# View checks: a component in each of its options

Use this when the user says "check this component", "check how it looks", or asks for all its states.
A rule with `look` in `check.json` renders each combination of values in headless Chromium.
The page shows a picture of each view, and the failing view beside the nearest passing view.

## Steps

1. Read the component. List its props, its states and what it gets from outside (data, context, language).
2. Make one dimension for each of them. Use the values in [values.md](values.md): empty, one long word, a long sentence, 0, many.
3. Write `mount(v, root)`. Render the real component. Put fake providers and made-up data here, and list them as assumptions.
4. Choose the look rules. Plant 2 faults and 1 harmless change for each rule that you expect to hold.
5. Run, then look at the pictures. A rule can hold on a view that is still ugly. Say what you see.

## Dimensions with a special meaning

| Key         | Effect                                                                          |
| ----------- | ------------------------------------------------------------------------------- |
| `width`     | Width of the window in pixels                                                   |
| `theme`     | `light` or `dark`: colour scheme, `data-theme` and the `dark` class on the page |
| `textScale` | Root font size in percent, for large text settings                              |

## Look rules

| `look`        | The view breaks it when                                                                  |
| ------------- | ---------------------------------------------------------------------------------------- |
| `renders`     | It throws, logs an error, or renders nothing                                             |
| `overflow`    | Something goes past the sides of the window, outside a scroll area                       |
| `clipped`     | Text is cut off (an ellipsis is permitted)                                               |
| `contrast`    | Text is below 4.5:1, or 3:1 for large text. Text on an image or gradient is not measured |
| `target-size` | A control is smaller than 24 by 24 px (inline links are permitted)                       |
| `names`       | A control has no name                                                                    |
| `overlap`     | Two texts are on top of each other                                                       |
| `custom`      | `look(v, root)` of the check file returns `holds: false`                                 |

A view that throws or logs an error breaks each look rule.

`look(v, root)` returns `{ applies, holds, expected, did, cause, bad }`. The page outlines the elements in `bad`.

## Example

```json
{
  "realPackages": ["react", "react-dom"],
  "aliases": { "@": "src" },
  "rules": [
    {
      "id": "R1",
      "entry": "check.tsx",
      "look": "overflow",
      "sentence": "The alert stays inside the window.",
      "source": "My guess",
      "method": "On every view",
      "versions": [{ "label": "HEAD", "target": "t" }],
      "faults": []
    }
  ]
}
```

```tsx
import { flushSync } from "react-dom";
import { createRoot } from "react-dom/client";
import { Alert } from "@code/src/ui/Alert";

export const dimensions = [
  {
    key: "text",
    label: "Text",
    values: [
      { value: "Saved", label: "short", why: "The usual text" },
      { value: "x".repeat(80), label: "one long word", why: "Cannot wrap" },
    ],
  },
  {
    key: "width",
    label: "Width",
    values: [320, 900].map((value) => ({ value, label: String(value), why: "Phone and desktop" })),
  },
];

export function mount(v: any, root: HTMLElement) {
  const app = createRoot(root);
  flushSync(() => app.render(<Alert text={v.text} />));
  return () => app.unmount();
}
```

The rest of `check.json` and `notes.json` are the same as in [example.md](example.md).

## Settings in `check.json`

- `realPackages`: packages that the component needs. Their own dependencies come with them.
- `nodeModules`: folders of packages in the repo. Default `["node_modules"]`.
- `aliases`: path aliases of the repo, such as `{ "@": "src" }`.
- `styles`: more CSS files, for example a built utility CSS. Paths start at the copied code. Imported CSS and CSS modules load by themselves.
- `limit`: the most views to render. Default 2000. Above it, the run takes a sample.
- `gallery`: up to this number of views, the page has a picture of each. Default 600.
- `RULE_CHECK_PLAYWRIGHT` (variable): a playwright package, if the skill does not find one.

## What a view check does not show

- Other browsers than Chromium, real devices and real fonts that did not load.
- Hover, focus and open menus, unless `mount` or a dimension puts the component in that state.
- The network is blocked. A component that asks for it is `unrun`, unless `network` is permitted.
- One page renders all views. A component that keeps state outside itself can carry it to the next view.

Pictures can show code text of a private product. Do not upload the page.
