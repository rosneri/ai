// Turns one rule into one normal test. Copy this file into the project.
// It works in `bun test` and in Vitest: `bun test` gives its own `test` for the name "vitest".
// In a project without Vitest, write "bun:test" there, so that the type check finds the name.
import { randomUUID } from "node:crypto";
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { test } from "vitest";

type Answer = string | undefined;

export interface Rule<Subject, Case> {
  /** The rule in one plain sentence. */
  says: string;
  /** Where the rule comes from: a written rule, a ticket, a person, the code, or "my guess". */
  source: string;
  cases: Iterable<Case>;
  /** For "when A, then B": true for the cases with A. Without it, the rule applies to each case. */
  applies?: (example: Case) => boolean;
  /** A text that says what is wrong with this case, or undefined when the rule holds. */
  breaks: (subject: Subject, example: Case) => Answer | Promise<Answer>;
  /** The real code: a function, or an object with functions. */
  subject: Subject;
  /** At least 2 changed copies of the subject that break the rule, each with a name. */
  faults: Record<string, Subject>;
  /** The subject, written in a different way. Each case must keep its outcome. */
  harmless: Subject;
  /** A question for a rule that today's code breaks. The test passes until no case breaks it. */
  open?: string;
}

/** `repair`: the check is not good, or its question is settled. The code is not the problem. */
export type State = "holds" | "broken" | "open" | "repair";

export interface RuleResult {
  says: string;
  source: string;
  state: State;
  why: string[];
  /** Cases that exist, cases where the rule applied, and cases that broke it. */
  cases: number;
  applied: number;
  broke: number;
  faults: number;
  examples: string[];
  open: string | null;
  file: string | null;
}

const FEWEST_FAULTS = 2;
const EXAMPLES = 3;
const TIME_LIMIT_MS = 60_000;

/** The test file, read from the call stack, because the two runners have no common way to ask. */
function testFile(): string | null {
  const found = /\/.*?\.rules\.test\.[cm]?[jt]sx?/.exec(new Error("where").stack ?? "");
  return found ? found[0].replace(/^\/+/, "/") : null;
}

/** For each case: the text that says what is wrong, or undefined. One case at a time. */
async function answersOf<Subject, Case>(
  rule: Rule<Subject, Case>,
  name: string,
  subject: Subject,
  cases: Case[],
): Promise<Answer[]> {
  const answers: Answer[] = [];
  for (const example of cases) {
    let answer: unknown;
    try {
      answer = await rule.breaks(subject, example);
    } catch (error) {
      throw new Error(`The check stopped in ${name}: ${String(error)}`, { cause: error });
    }
    if (answer !== undefined && typeof answer !== "string")
      throw new Error(`"breaks" must give a text or undefined. In ${name} it gave ${answer}.`);
    answers.push(answer);
  }
  return answers;
}

async function resultOf<Subject, Case>(
  rule: Rule<Subject, Case>,
  file: string | null,
): Promise<RuleResult> {
  const faults = Object.entries(rule.faults ?? {});
  const result: RuleResult = {
    says: rule.says,
    source: rule.source,
    state: "repair",
    why: [],
    cases: 0,
    applied: 0,
    broke: 0,
    faults: faults.length,
    examples: [],
    open: rule.open ?? null,
    file,
  };
  const { why } = result;
  try {
    const all = [...rule.cases];
    const cases = all.filter((example) => rule.applies?.(example) ?? true);
    result.cases = all.length;
    result.applied = cases.length;
    const real = await answersOf(rule, "the real code", rule.subject, cases);
    const wrong = real.filter((answer) => answer !== undefined);
    result.broke = wrong.length;
    result.examples = wrong.slice(0, EXAMPLES);
    if (wrong.length > 0 && rule.open === undefined) result.state = "broken";

    if (cases.length === 0) why.push(`The rule applied to none of the ${all.length} cases.`);
    if (faults.length < FEWEST_FAULTS)
      why.push(`It has ${faults.length} planted faults. It needs ${FEWEST_FAULTS} or more.`);
    for (const [name, subject] of cases.length > 0 ? faults : []) {
      const answers = await answersOf(rule, `the planted fault "${name}"`, subject, cases);
      const found = answers.some((answer, i) => answer !== undefined && real[i] === undefined);
      if (!found) why.push(`It missed the planted fault "${name}": no new case broke.`);
    }
    if (rule.harmless === undefined) why.push("It has no harmless change.");
    else {
      const answers = await answersOf(rule, "the harmless change", rule.harmless, cases);
      const changed = answers.filter(
        (answer, i) => (answer === undefined) !== (real[i] === undefined),
      ).length;
      if (changed > 0) why.push(`The harmless change gave ${changed} cases a new outcome.`);
    }
    if (rule.open !== undefined && cases.length > 0 && wrong.length === 0)
      why.push("The question is settled: no case breaks the rule now. Remove `open`.");
  } catch (error) {
    why.push(error instanceof Error ? error.message : String(error));
  }
  if (result.state !== "broken" && why.length === 0)
    result.state = rule.open === undefined ? "holds" : "open";
  return result;
}

export function checkRule<Subject, Case>(rule: Rule<Subject, Case>): void {
  const file = testFile();
  test(
    rule.says,
    async () => {
      const result = await resultOf(rule, file);
      // The runner script sets this folder. Without it, the rule is only a test.
      const folder = process.env.RULE_TEST_RESULTS;
      if (folder) writeFileSync(join(folder, `${randomUUID()}.json`), JSON.stringify(result));
      if (result.state === "holds" || result.state === "open") return;
      const broke =
        result.broke > 0 ? [`${result.broke} of ${result.applied} cases break the rule:`] : [];
      throw new Error([...broke, ...result.examples, ...result.why].join("\n"));
    },
    TIME_LIMIT_MS,
  );
}
