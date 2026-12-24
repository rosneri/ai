# Libraries in the guide page

The page loads no code from the internet. These copies come with the tool and are checked on every
change against the published packages.

| File                       | Package                          | License      |
| -------------------------- | -------------------------------- | ------------ |
| `mermaid-*.min.js`         | `mermaid`, dist/mermaid.min.js   | MIT          |
| `diff2html-*.min.js`       | `diff2html`, diff2html-ui-base   | MIT          |
| `diff2html-*.min.css`      | `diff2html`, diff2html.min.css   | MIT          |
| `highlight-*.min.js`       | `@highlightjs/cdn-assets`        | BSD-3-Clause |

`LICENSES.txt` holds the license texts. To update one, change its version in
`pr-review-guide/tests/browser/package.json`, run `npm install` and `node vendor.cjs --write` there,
and change the file name in `template.html`.
