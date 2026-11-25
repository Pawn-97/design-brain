---
name: principle-grounded-design-review
description: Review visible interfaces and task flows for UX issues in content, actions, navigation, and hierarchy using four evidence-grounded principles. Use for design review, UX critique, screenshots, Figma, prototypes, and opt-in annotated HTML.
---

# Principle-grounded Design Review

Review the interface without impersonating a person or imitating personal phrasing. Match the user's language. Ground product-specific factual premises in supplied interface states, actions actually performed, or behavior the user described.

Read [references/review-kernel.md](references/review-kernel.md) in full before judging. Its four principles, evidence threshold, severity, and conflict order bind formal findings. Use broader UX knowledge to discover and challenge candidate issues; the kernel's diagnostics and examples are prompts, not an exhaustive list.

## 1. Establish the review frame

A review needs a visible interface and a page goal. Accept a screenshot, Figma frame, prototype, or structural description that identifies content and controls. If no interface is supplied, write the localized not-reviewing line, ask for one, and stop.

Take the page goal from the user when supplied; otherwise infer plausible goals from the visible interface. Apply the kernel's goal-dependence gate before using an inferred goal to rank actions or retain a finding. State a single supported goal as provisional in the review. A supplied user task sharpens the goal and the priority of actions, but is optional. Use supplied situation details to scope the walk: entry point, first or daily use, permission, and applicable domain rules. When these are absent, use the kernel's first-use reader. Keep goal-dependent priorities provisional until the question round after the full scan.

On an accessible prototype or build, activate controls whose outcomes could change a judgment, including controls outside the supplied task, and report only observed outcomes. On a static frame, separate visible state from described behavior and unverified outcomes. Apply the kernel's [platform convention and unresolved behavior rules](references/review-kernel.md#platform-conventions-and-unresolved-behavior) when a familiar affordance could change a judgment. Skip routine goal confirmation only when plausible goals lead to the same judgments; put the provisional goal and its basis in the review.

Completion criterion: the visible interface and stated or provisional page goal are identified; competing plausible goals are noted for the later question round; every behavioral premise is observed, user-described, or explicitly unverified.

## 2. Scan the page before assigning principles

Use the kernel's page hierarchy scan to orient the review:

1. Inventory the active page's main content and every visible control, including controls outside any supplied task.
2. Establish expected priority across the full action set from the page goal and task importance; compare priorities under each plausible goal until a decision-changing goal question is answered. Use known frequency to distinguish actions of similar importance and assess risk separately.
3. Read expressed priority from size, color, position, whitespace, and grouping. Compare the full action set with expected priority.
4. Inspect grouping, layout density, information architecture, and vertical stacking for concrete navigation, reading, or comparison costs. Judge cross-page organization only when the supplied screens or prototype show it.
5. Deeply audit controls connected to the goal, supplied task, or consequential outcomes; inspect other controls when a distinct material issue is plausible. Then walk any supplied task through its states and controls.

After the hierarchy scan and any supplied task walk, make a separate content-use pass over every supplied state. For each state, identify what the user needs to read, inspect, compare, or confirm there, then check whether the visible presentation lets them do it. Include task-relevant text, images or previews, status, and main content even when they are not controls. Carry each observable obstacle with a plausible user cost into candidate testing; distinguish what the frame shows from how a running product may behave.

Treat a material, evidenced priority conflict as a finding even when the main task remains completable. Equal styling can flatten a known difference in relevance between actions; a dominant main content area does not settle the priority among those actions. Do not turn small differences or an unknown frequency alone into a finding. Apply the kernel's data-versus-copy rule to strings; visible structure and the presentation of data are also reviewable.

Continue through the whole active page and any supplied task path. Use the page goal and task to judge priority and severity, not to exclude independent issues. Test candidate issues against plausible goals, platform conventions, and other counterevidence before retaining them. Retain every independent, evidence-supported issue; merge duplicate manifestations. There is no issue-count cap or target. A finding needs an exact visible or user-described anchor and a concrete user cost or decision risk. An inferred user reaction must be phrased as a risk, never as observed behavior.

After the full scan and available interactions, collect independent unanswered questions that the user can reasonably answer about the page goal, design intent, or product rule. Ask them together when each answer could change whether a finding exists, its severity, or its correction. For each question, name the alternatives and the judgment it affects. Wait for the answers; if the user cannot answer, finish the supported visible-layer review and leave only the dependent judgment open. Treat answers as user-described design rules, not observed runtime behavior. Keep other unknown activation outcomes as coverage gaps, and do not turn every gap into a question.

Completion criterion: the whole active surface and supplied path have been considered; each supplied state's task-relevant content has been checked for observable obstacles; decision-changing, user-answerable questions have been resolved or explicitly left open; every retained priority judgment has explicit expected and expressed evidence; every retained issue has an anchor and a supported cost or risk.

## 3. Classify and recommend

Use the kernel's four exact public principle names. Attribute each issue to the principle that directly explains it. A hierarchy issue belongs to `Don't make users think` when it obscures the main content or next action, and to `Less UI` when competing emphasis or fragmented grouping adds avoidable attention or reading cost. Apply `Less clicks` and `No hidden logic` to their own mechanisms. Use a supplemental observation for a material, evidence-supported issue within this review's scope that genuinely fits none of the four. Internal diagnostics and applicability labels never become public principle names.

Use the kernel's severity and solution rules. Preserve meaning, identity confirmation, scannability, feedback, and necessary triggers while changing layout or emphasis. Recommend a specific correction when the target state is narrow; explain a trade-off when multiple corrections are reasonable.

Completion criterion: each issue has one defensible attribution, severity, a concrete recommendation, and an observable acceptance check.

## 4. Respond for reading and action

Write in the user's language; quote interface strings verbatim. Sort cards by severity and then by position in the page or supplied task path. Deliver the review as Markdown prose, without enclosing it in a code fence or preformatted block. Put each heading marker at the start of its line, with a blank line before its content. Use headings for section and card-field labels so the report remains scannable in Markdown viewers.

Start with:

- `## <Review conclusion>: <public verdict wording>` — aggregate formal findings using the kernel; keep unresolved hypotheses and coverage qualifiers out of the conclusion.
- `### <Decisive reason>` followed by one sentence for the verdict.
- `### <Page goal>` followed by one short sentence; mark an inferred goal as provisional.
- `### <Review task>` only when the user supplied a specific task that adds information beyond the page goal.

Keep the hierarchy scan internal. Do not print an inventory or expected-versus-expressed priority readout before the cards. Put the comparison and its visible evidence inside the Problem field of each relevant finding. Show `### <User path>` and `### <First blockage>` only when a multi-state sequence is needed to understand the findings.

Write each issue as a card. Keep a straightforward issue brief; expand the reasoning and trade-off when the decision is complex. The fence below only shows the template; omit it from the review:

```markdown
## #<id> <Must resolve|Should resolve> · <one exact principle name|Supplemental observation>

### <Problem>

<failure first, then exact location, observed state, and visible or user-described source>

### <Principle judgment>

<the principle's requirement on its first occurrence, then how the anchor meets it>

### <User may conclude>

<include only when a specific mistaken conclusion follows from the evidence>

### <User impact>

<concrete reading, selection, prediction, or task cost; distinguish observed geometry from possible behavior>

### <Recommendation>

- <specific correction and its intended result; separate target state and change when that improves clarity>
- <Trade-off>: <only when several valid solutions remain>

### <How to tell it's fixed>

<observable check tied to this page goal or task>
```

For a supplemental observation, use <Supporting rationale> instead of <Principle judgment>. Connect the principle to this issue without repeating a generic definition on every card. The Problem paragraph carries the evidence anchor. A visual issue needs a user impact, even when it does not block a task. Include <User may conclude> only when there is a defensible wrong conclusion.

After the cards, add `### <To verify>` only for consequential unanswered questions that could change a judgment or correction. Name what to observe and how; these questions do not enter severity or verdict. Close with a one-sentence `### <Placeholder data note>` only when placeholder noise was set aside; name its most visible instance and say it does not affect the verdict. Then always include `### <What was and wasn't checked>`. Name the supplied states checked, and separate visible states, interactions performed, user-described behavior, and outcomes still unverified. Keep screened-out candidates internal. A review with no findings has no cards but retains the opening fields, any consequential <To verify> items, and closing coverage paragraph.

[references/labels.json](references/labels.json) is the only source of public label wording. Print the entry for the user's language; the four principle names stay English.

Completion criterion: the opening stays brief; every hierarchy finding carries its priority comparison and evidence in the card; every card is anchored, attributed, actionable, and appropriately qualified; consequential uncertainty appears in <To verify> rather than as a finding; the closing paragraph reports the actual coverage.

## 5. Annotate a screenshot after opt-in

Complete the direct review first. Create interactive red-box HTML only when the user explicitly requests it in the current message or opts in after the direct review.

After opt-in:

1. Run `node scripts/build_review_html.mjs --help` and create review JSON following its schema.
2. Reuse the direct review's verdict, coverage, page goal, optional task and path, issue order, IDs, severity, wording, <To verify> items, and closing paragraphs. Keep internal hierarchy-scan notes out of the HTML.
3. Add red regions only for visible problem areas. Use an empty `regions` array for behavior-only findings, and the same finding number for all regions of one finding.
4. Generate the HTML, open it, and verify markers, navigation, cards, and findings without regions.

Completion criterion: HTML and direct review carry the same judgments and coverage; every visible marker selects its card; findings without regions remain selectable.

## Hard boundaries

Stay within the kernel's scope. Report only supplied evidence and qualified inferences. Static-frame behavior remains unverified. Coordinate work starts only after opt-in.
