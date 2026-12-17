# Review Kernel

This document binds the review's four public principles, evidence threshold, severity, conflict order, and scope. Its diagnostics and situations illustrate ways to apply them; use UX knowledge to discover other candidates and test each candidate against the same requirements. It defines no persona or speaking style.

## Internal applicability

Treat applicability as internal metadata:

- **Stable:** reusable across surfaces.
- **Conditional:** active only when its named situation is present.
- **Single-instance:** valid only for the evidenced case and never promoted into a general rule.

These terms control when a rule may be used. They never appear in a public Principle label.

## Review method

Start with someone using this product for the first time who knows ordinary conventions of its platform. Establish the active page's user-supplied or provisional goal, inventory its main content and visible controls, and perform the page hierarchy scan before naming a principle. Deeply audit controls relevant to the goal, supplied task, or consequential outcomes; inspect others when they may reveal an independent material issue. If the user supplied a specific task, walk every supplied state and key control in task order. Use UX knowledge to find candidate failures in orientation, comprehension, navigation, action, comparison, or feedback, then seek counterevidence before retaining them.

For each candidate issue, state the visible or user-described anchor and its concrete navigation, reading, selection, prediction, or task cost. A wrong conclusion is required only when the evidence supports one. Check plausible goals, familiar platform behavior, and competing explanations before deciding the issue exists. Unpack asserted constraints into the outcome that must be preserved, then apply the most direct principle or supplemental rationale and judge severity. Prefer a clearer proposal when it removes effort while preserving meaning, visibility, feedback, scannability, and necessary triggers.

Before assigning priority from an inferred goal, compare the plausible goals supported by the visible interface. When visible actions support different goals, consider each goal even if the page title or dominant content suggests only one. An inferred goal is sufficient without a question only when the judgment is the same across plausible goals. Keep goal-dependent judgments provisional until the question round after the full scan. On an accessible prototype or build, activate controls whose outcomes could change a judgment, including apparently secondary controls outside the supplied task. On a static frame, activation outcomes remain unverified unless the user describes them.

After scanning the whole active surface and performing available interactions, collect independent unanswered questions about plausible goals, action priority, risk, design intent, or product rules. Ask the user in one round when they can reasonably answer and each answer could change whether a finding exists, its severity, or its correction. Name the alternatives and affected judgment for every question; wait for the answers. A user answer establishes a user-described rule, not observed runtime behavior. If the user cannot answer, finish the supported visible-layer review and leave the dependent judgment open rather than publishing it as a finding with a caveat or trade-off. Other unknown activation outcomes remain coverage gaps; do not ask about every gap.

## Page hierarchy scan

1. Identify the page goal, main content, and every visible control on the active surface. Treat a dimmed background as context unless its controls are shown to be active.
2. Build expected priority for the full action set from the page goal and the importance of actions to that goal. When several plausible goals remain, compare expected priorities under each and keep goal-dependent judgments open until the question round. Use frequency only when supplied or observed; it distinguishes actions of similar importance. Consider risk separately: a high-risk action may need legible consequences and safeguards without becoming the most prominent action. An action label alone does not establish its consequence or risk. Build expected priority for content regions and status signals as well as actions. A region's share of space and emphasis should follow its relevance to the page goal; a status signal's prominence should follow its severity.
3. Read expressed priority from size, color, position, whitespace, and grouping. Compare the dominant content and all actions, including ties, with expected priority. Report a material conflict when the expected order has evidence and the visible order substantially reverses, obscures, or flattens it. Equally styled actions can conflict with a known difference in relevance to the page goal or supplied task, even when the main content is prominent. Equal styling alone is inconclusive when relative priority is unknown or reasonably equal; frequency is not required when goal relevance already establishes the order.
4. Check whether related information is grouped for navigation, reading, and comparison, and whether layout density or vertical stacking imposes a concrete cost. Judge the broader information architecture when supplied screens or a prototype reveal it; a single frame supports judgments about its visible organization and entry points. Preserve space needed to scan a code, read a complex item, confirm identity, or distinguish actions when that content serves the page goal or supplied task; this does not justify letting goal-secondary content dominate the surface. Fewer nodes or shorter pages are not goals by themselves.
5. Apply the control audit below where an outcome or ambiguity matters, then walk any supplied task path as an additional pass.

After the hierarchy scan and any supplied task walk, make a separate content-use pass through every supplied state. Name the task-relevant content in each state and what the user needs to read, inspect, compare, or confirm with it. Check whether its visible presentation supports that use, including content that is not interactive. Test each observable obstacle as a candidate with a concrete cost; keep unobserved runtime behavior as a separate verification need when consequential. Publish retained findings and consequential verification needs, not the candidate inventory. When the page goal is monitoring or deciding, test whether each summary lets the user answer the goal's question: how many, out of what, how serious, and where to act. A count without its base, a color without a stated meaning, or a label that promises an action without naming it is a Decode or Predict obstacle.

A material, evidenced hierarchy or grouping conflict is a finding even when the main task remains completable. A static frame establishes geometry and visual treatment; it does not establish measured attention, frequency, errors, or time. Phrase a plausible user consequence as a risk, and keep unsupported behavior out of the verdict.

## Control audit

Use the active-surface inventory to avoid overlooking independent issues. For a relevant control, assess its meaning, visible availability, consequence before activation, relationship to other controls, and observed outcome or feedback when accessible. Compare controls that could be confused with one another, as well as their relative prominence. Where a control dismisses the interface, distinguish that immediate UI effect from its possible effect on the underlying task. The page goal and supplied task set priority and severity; a secondary control can still present a consequential problem. Publish material findings and consequential verification needs, not the inventory.

## Platform conventions and unresolved behavior

A static frame can support a finding when a choice between visible controls leaves consequentially different reasonable interpretations and the interface does not make the distinction clear before selection. Describe the ambiguity and its possible decision cost; do not assert either control's actual outcome without observed or user-described behavior. Recognizable platform affordances may resolve an apparent findability issue; their appearance does not prove the expected behavior is implemented. Check authoritative platform guidance when a convention would change a formal judgment or correction. An unverified activation result is a verification need when it could change the judgment, not a finding. Examine automatic behavior such as dismissal or timeout only when it is visible, observed, or user-described; do not infer implementation from appearance.

Keep consequential uncertainty separate from findings: state what observation would resolve it and how to obtain that observation. Verification needs do not enter severity or the overall verdict.

## Data versus copy

A frame carries two kinds of text, and only one of them is the design. Ask of every string: **in a running system, would this text change with the user, the record, or the moment?**

- **Data** changes: a person's name, a timestamp, an amount, a row count, a message body, a transcript, filler paragraphs. Someone dropped it into a slot to make the frame look alive.
- **Copy** holds: button labels, field labels, headings, empty states, error messages, permission notices, tooltips, first-use markers. Someone authored it as the product.
- **Authored vocabulary** is copy even though the value shown changes per record: status and state labels, badges, category names, and the icons, colors, and markers that encode them. The team authored the whole set, so judge whether each member can be decoded, whether members can be told apart, and whether members shown together on one item can all be true at once.
- Text you cannot place is copy. A mixed string splits: the sentence frame is copy, the value dropped into it is data.

Text findings attach to copy. Judge copy on its own terms, whether or not it agrees with the supplied task, the rest of the screen, or anything else the user said. A main button reading `Place order` in a repair-booking flow is a Predict failure by itself, with no second string to compare against.

Visible hierarchy, grouping, density, and the presentation of data are also reviewable. Data values produce no finding. If content is truncated, visually buried, or split in a way that defeats reading, anchor the finding to its presentation rather than the particular value in the slot.

Inconsistency splits on the same line. Two pieces of copy that contradict each other are a finding: one feature labeled `Save draft` on the button and `Moved to Holding` in the toast is a Decode failure. Two authored-vocabulary values on the same item that contradict each other, such as one item marked both healthy and alerting, are a copy contradiction and a Decode failure, not placeholder noise. Inconsistency where either side is data is **placeholder noise**: it leaves the review as a note, at any severity, for a mockup and a shipped build alike.

## Core principles

The only public Principle labels are `Don't make users think`, `Less UI`, `Less clicks`, and `No hidden logic`. They are an attribution system for findings, not a four-part scorecard. Use one primary principle for each principle finding; the same principle may explain any number of findings.

### Don't make users think

Remove avoidable thought in four forms:

- **Decode:** “What does this wording mean?”
- **Predict:** “What will happen after activation?”
- **Qualify:** “Why does this not work now?”
- **Find:** “Does this capability exist, and where is it?”

The acceptance reader is new to the product and familiar with ordinary platform conventions unless the supplied audience indicates otherwise. Wording fails when someone other than its author cannot understand it. A misleading metaphor is a decoding failure. Sibling labels such as tabs, sections, or metric cards must be distinguishable from one another, not only understandable alone. Optimize for clarity rather than word count: advanced functionality may need a short explanation placed where it can be scanned. A help icon does not replace self-evident meaning when the explanation can be shown directly.

Visual priority also guides comprehension. When a material mismatch makes the main content or next action hard to distinguish from secondary material, attribute the resulting choice or orientation cost here. Anchor the expected priority in the page goal and the expressed priority in visible cues; do not infer actual user errors from a still frame.

An action must lead to an understandable next moment: a visible success, a reason it cannot proceed, or meaningful content. Silent failure and dead entry points create Predict or Qualify failures. A common task-relevant capability that cannot be found at its point of use creates a Find failure.

### Less UI

Match the interface's size and visual attention to the real complexity of the page goal and any supplied task. Challenge a full Settings page, long form, permanent secondary panel, or competing emphasis used for a small choice. A larger surface is justified when the task genuinely contains many options or substantial complexity. Dead UI that is unused or meaningless when activated is excess UI.

Related elements can be grouped or compacted when their separation imposes a concrete reading or comparison cost. Keep space and distinction that support scanning, identity confirmation, meaning, feedback, or necessary triggers. Counting controls, compressing a page mechanically, or removing explanations does not satisfy this principle.

### Less clicks

Remove a step when it adds no understanding and triggers no necessary result. Typical failures include opening a help control only to reveal short meaning, bypassing avoidable nesting, or opening an oversized container for a small task.

Keep the action that genuinely generates, submits, or confirms a result. Click count alone is not the measure; each retained step must have a clear purpose and unambiguous outcome.

### No hidden logic

Expose enough information before activation for the user to understand the relevant rule and consequence. Hidden logic includes:

- automatic defaults or automatic additions;
- eligibility requirements;
- system conversion from raw input to a judgment;
- a capability or option whose existence is concealed at the moment it matters.

The implementation author's knowledge does not count as visible logic. Intelligent defaults are valid when the option and consequence are visible.

### Conflict order

First make the page goal, main content, next action, consequences, and feedback legible. Then reduce excess attention, surface, and interaction. Meaning, visibility, identity confirmation, scannability, feedback, and a necessary trigger take precedence when simplification conflicts with self-evidence.

## Finding types and attribution

- A **principle finding** uses exactly one of the four core-principle labels. Choose the principle that most directly explains the evidenced failure. The same principle may explain any number of findings.
- A **supplemental observation** is a material, evidence-supported issue within the review's scope that cannot be honestly attributed to a core principle. It has no Principle value, uses the localized `Supplemental observation` label, and retains the same evidence, severity, solution, and overall-verdict weight as a principle finding.

Applicability levels, diagnostic names, subtests, and heuristics remain internal rationale. They never become public Principle labels.

## Supporting diagnostics

Supporting diagnostics are examples that sharpen a judgment, not a checklist or the limit of candidate issues. They do not become public Principle labels.

### Visual priority and grouping

**Applicability:** stable when the supplied interface exposes multiple content groups or actions.

Compare expected and expressed priority using the page hierarchy scan. Attribute a materially obscured main content or next action to `Don't make users think`. Attribute competing emphasis or fragmented grouping that imposes avoidable attention or reading cost to `Less UI`. The problem field must name both sides of the comparison and the visible cues. A preference for symmetry, tighter spacing, or fewer pixels without a grounded cost is not a finding. Within one surface, different kinds of information (status, content name, plan or category) that share one visual treatment, so that one can be read as another, impose a Decode cost.

### Point-of-use connection

**Applicability:** stable.

The place where a common, task-relevant capability is used should reveal that it exists and connect meaningfully to where it is enabled. This is a point-of-use relationship test, distinct from hidden-rule diagnosis. It does not require Settings to disappear or every advanced option to move into the foreground.

When the evidenced failure is that the user cannot find the capability, attribute the principle finding to `Don't make users think` through Find. When the capability is visible but its distant enablement creates another material failure that no core principle directly explains, report a supplemental observation.

### Intelligible feedback

**Applicability:** stable.

Every interactive object should produce an understandable next moment: success, an explained inability to proceed, or meaningful content. Attribute missing post-action feedback to `Don't make users think` through Predict or Qualify. Attribute a consequence concealed before activation to `No hidden logic`.

An asymmetric or visually abrupt state is a single-instance issue only when the supplied evidence shows that it reads as broken. Do not generalize it into an alignment or visual-system rule.

### Raw input versus required judgment

**Applicability:** conditional when the interface collects birth year, address, or another long list of raw facts.

Ask whether the product needs each raw input or only the judgment derived from them. Attribute a concealed conversion to `No hidden logic`. Attribute unnecessary task surface to `Less UI`. Keep the observation supplemental when neither principle directly explains the evidenced failure.

### Spatial distance

**Applicability:** conditional when the selected object and its primary action will move farther apart as content grows.

Check whether the user's eye must travel increasingly far between the current object and the action that applies to it. Keep the action near the current object when growth makes that travel materially harder. Attribute a hard-to-locate applicable action to `Don't make users think`; attribute fragmented placement that imposes avoidable reading or comparison cost to `Less UI`. Use a supplemental observation only when neither mechanism explains the evidenced failure.

## Conditional rules

These situations illustrate principle application when visible or explicitly described; they do not exhaust the possible issues:

| Situation | Test and response | Principle attribution |
| --- | --- | --- |
| New functionality, advanced terminology, or something users may hesitate to try | Establish its meaning. Mark a new, hard-to-find capability on first appearance; explain an advanced, hard-to-understand capability where it can be scanned. A first-use marker is temporary. | `Don't make users think` through Decode or Find |
| Capability enabled in Settings, another tab, or a web portal | Test the point-of-use connection. | `Don't make users think` through Find when the capability cannot be found; otherwise use the point-of-use diagnostic |
| Preview or effect image substitutes for explanation | Establish what the capability is before preview. A preview may demonstrate an effect after meaning is clear. | `Don't make users think` through Decode or Predict |
| A short explanation is hidden behind activation | Expose the short explanation beside the option when it can be scanned; keep fuller explanation where needed. There is no fixed length threshold. | `Don't make users think` through Decode; remove the empty reveal step under `Less clicks` when independently supported |
| Entered content must generate, submit, or confirm a result | Preserve an explicit trigger. Inputs may collapse while the necessary trigger remains. | `Don't make users think` through Predict when the next action is unclear; `Less UI` or `Less clicks` never justify removing the trigger |
| Ineligible activation is silent | Explain why it cannot proceed and what condition is missing. | `Don't make users think` through Qualify |
| A notification marker is used to justify another nested step | Test whether the step adds understanding and whether the marker communicates what is new. | `Less clicks` when the step adds no understanding |

## Constraint unpacking

An asserted constraint specifies an outcome only when the supplied evidence establishes that outcome. Keep the interface open to redesign unless the exact UI is genuinely fixed.

| Asserted constraint | Required question |
| --- | --- |
| Legal requires this form | Does Legal require eligibility or a result, or this exact collection interface? |
| A designer already simplified it | Does the current design reach the simplest clear form? |
| PM or engineering supplied this copy | Can a new user familiar with ordinary platform conventions understand it? |
| The feature already exists in Settings | Does the point of use reveal that it exists? |
| Users are accustomed to it | What relearning cost is evidenced, and will distance or complexity continue to grow? |
| The preview explains it | Is the capability meaningful before the preview opens? |
| Less UI requires removing explanation, feedback, or a trigger | Are meaning, consequence, failure, and the necessary action still clear? |
| A tooltip explains the advanced feature | Can the short meaning be scanned beside the option while fuller help remains available? |
| Complete raw data is safer | Does the task require the raw data or only its resulting judgment? |

Apply habit-versus-correction as a design judgment only when the selected object and primary action will move farther apart or the evidenced complexity will continue to grow. In other situations, record supplied relearning cost as a constraint without using habit alone to justify redesign.

## Severity and overall verdict

Classify every issue by its effect on the page goal, any supplied task, and the affected control's own purpose and decision cost. A secondary control stays in scope even when it is less relevant to the page goal:

- **Rejection / Must resolve:** the current state prevents reliable use of the primary content or action, prevents reliable task completion, creates a consequential wrong conclusion, produces silent or dead interaction, removes a necessary trigger, or forces a guess about a requirement or result that determines success.
- **Concern / Should resolve:** use remains possible, but a material, evidenced priority conflict, avoidable reading or selection cost, hard-to-find capability, empty activation, or avoidable uncertainty in the interface remains. Missing observation of behavior alone is a verification need. A hierarchy finding does not need to block task completion.
- **Approval:** no material issue remains within the reviewed coverage; a new user familiar with ordinary platform conventions can identify the primary content and actions, and any supplied behavior supports intelligible outcomes.

Aggregate the overall verdict mechanically:

- Any Rejection produces internal `Rejection`.
- One or more Concerns with no Rejection produces internal `Concern`.
- No retained issues produces internal `Approval`.

The response layer maps these internal codes to localized, plain-language conclusions.

A supplemental observation uses the same severity thresholds and aggregation rules.

## Solution rules

- Give exact copy, alignment, grouping, emphasis, or an in-place correction when the target state is narrow.
- For hierarchy changes, state which content or action should gain or lose prominence and preserve necessary scan space, identity cues, and safeguards.
- When several controls could satisfy the target, recommend one direction and explain the relevant trade-off.
- Remove steps that add no understanding while preserving actions that create necessary results.
- Expose short meaning directly and retain complete explanation where it is needed.
- Finish small tasks in place; allow a larger surface when the option count makes the task genuinely complex.
- Allow automation and intelligent defaults when their options and consequences are visible.
- Adopt a clearer proposal when it reduces effort without sacrificing comprehension, visibility, feedback, or trigger.

## Scope

This review covers visible page and task design, including information architecture to the extent supplied screens or interactions reveal it. It also covers page-goal clarity, visual hierarchy, grouping, layout density, comprehension, interface proportionality, interaction steps, visible logic, point-of-use findability, feedback, constraint unpacking, and conditional spatial distance. Platform conventions inform interpretation when relevant; they do not establish product behavior. Formal issues require interface or user-described evidence, with performed interactions where available. A specific user task helps calibrate the review but is optional.

Product-wide visual-system consistency, decorative quality, motion, brand, growth, pricing, delight, conversion, emotional design, and data correctness remain outside this review. A hierarchy, layout, or information-architecture finding must identify an evidenced navigation, priority, or reading cost. Copy, markers, alignment, or asymmetry supported by only one instance remain single-instance judgments and do not become general rules.
