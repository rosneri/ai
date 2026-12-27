# run.json, format 1

`run.mjs` writes it. `render.mjs` reads it, and stops if a necessary field is missing.
`format` goes up when a field goes away or gets a different meaning. A new field does not change it.

## The run

| Field                          | What it says                                                                                                                           |
| ------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| `format`                       | Version of this data: 1                                                                                                                |
| `name`, `title`                | Short name, and the question that the run answers                                                                                      |
| `startedAt`, `durationSeconds` | Start time (ISO 8601, UTC) and length of the run                                                                                       |
| `result`                       | `verdict` (the worst of all rules), `rulesChecked`, `rulesBroken`, `sentence`, `perRule` (sentence by rule id)                         |
| `environment`                  | `name`, `note`                                                                                                                         |
| `targets`                      | For each copy of code: `id`, `repo`, `commit`, `commitDate`, `paths`                                                                   |
| `dataFiles`                    | For each data file: `repo`, `commit`, `path`, `sha256` (first 16 characters)                                                           |
| `standIns`                     | For each stand-in: `name`, `permittedUse`                                                                                              |
| `realPackages`                 | npm packages that the bundle has                                                                                                       |
| `command`                      | The command that makes this run again                                                                                                  |
| `simple`                       | The simple view: `parts` (`name`, `text`), `rule` (bullets), `story` (`label`, `value`, `mark`: `good` or `bad`), `decision` (bullets) |
| `rules`                        | One entry for each rule                                                                                                                |
| `limits`                       | `notTried`, `assumptions`, `dataAge`, `notRead`: lists of sentences. None can be empty                                                 |

## A rule

| Field                                | What it says                                                                                                                                               |
| ------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`, `sentence`, `source`, `method` | The rule, where it comes from, and how it is checked                                                                                                       |
| `verdict`, `reason`                  | See result-words.md. `reason` is there for `unrun`                                                                                                         |
| `total`, `tried`, `applied`, `broke` | Cases that exist, that ran, where the rule applied, that broke it                                                                                          |
| `sample`                             | `null`, or `size`, `total`, `seed`                                                                                                                         |
| `dimensions`                         | `key`, `label`, `plain` (index), `values` (`label`, `why`)                                                                                                 |
| `outcomes`                           | One character for each case: `0` did not apply, `1` held, `2` broke, `-` not in the sample. `null` above 200,000 cases. The last dimension changes fastest |
| `grid`, `cells`                      | The two dimensions of the grid (`rows`, `cols`), and for each cell `tried`, `applied`, `broke`, `example`                                                  |
| `answers`, `answersTitles`           | For two codes: `first`, `second`, `count`, `applied`, `broke`                                                                                              |
| `versions`                           | For each commit: `label`, `commit`, `tried`, `applied`, `broke`, `same`                                                                                    |
| `faults`                             | `name`, `kind` (`fault` or `harmless`), `where`, `change`, `broke`, `newFailures`, `ok`                                                                    |
| `findings`                           | One for each cause                                                                                                                                         |
| `casesFile`, `casesFileHas`          | The CSV file beside the page. It has all cases, or only failing cases above 100,000                                                                        |
| `gallery`, `galleryHas`              | View checks only: for each picture `src`, `outcome`, `labels`, and what the page has                                                                       |

## A finding

| Field                                 | What it says                                                                                        |
| ------------------------------------- | --------------------------------------------------------------------------------------------------- |
| `id`, `cause`, `count`                | Id, cause key, and number of failing cases                                                          |
| `title`, `story`                      | From `notes.json`. `{key}` in a story line becomes the value of the smallest case                   |
| `units`, `unitsTitle`                 | The things that failed, and the name of the list                                                    |
| `shared`                              | Values that all failing cases of this cause have                                                    |
| `smallest`, `nearest`                 | Lists of `key`, `label`, `value`, `differs`. `nearest` is `null` when no case passes                |
| `expected`, `did`                     | From the check, for the smallest case                                                               |
| `visual`                              | `null`, or a picture: see methods.md. A view check gives `shots`: `title` and `src` of each picture |
| `firstCases`                          | The first 5 failing cases                                                                           |
| `affects`                             | `text`, and `basis`: `known` or `guess`                                                             |
| `shows`, `probableCause`, `confirmed` | Three lists that stay apart                                                                         |
| `question`                            | A question for the user, or `null`                                                                  |
| `code`                                | `repo`, `commit`, `file`, `line`, `note`, `snippet`, `href` (opens the local file in the editor)    |
