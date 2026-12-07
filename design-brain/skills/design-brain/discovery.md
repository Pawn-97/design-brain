# Discovery

Goal: write `discovery.md` so a reader can see the problem as the jobs users are trying to get done: who, in what situation, how they do it today and where they get stuck, what they worry about, and how they will know the job is done. Design builds on these jobs. Every product fact must have a source the reader can open. The reader should also see what colleagues have already settled or are still debating in Zoom, so the designer doesn't reopen settled points or miss open ones.

## 1. Think through the requirement

Read the user's original request and `product-packs/<slug>/index.md` (the product map; the slug is in Products owned in `personal/profile.md`). If `product-packs/<slug>/ux-patterns.md` also exists, read it for confirmed UI patterns and team UX conventions on this product (visual/interaction conventions only — never a substitute for Technical Library product facts). If the map doesn't exist yet, first tell the designer in one sentence that this is the first design for this product, so you are building its Technical Library map once (a few minutes), then build it per `<plugin>/shared/technical-library.md` → Building a map. If the product isn't in Products owned, add its row (slug from the Technical Library URL) before building. If the product isn't in the Technical Library, continue without a map. Work out which product capabilities the requirement touches and which facts could change your understanding of it.

**Cross-requirement conflict radar:** run `python3 "<plugin>/scripts/workbench.py" siblings --root . --requirement <ID>` to inspect other active requirements in the same product line. If any sibling requirement appears to touch the same surface, navigation entry, or component, peek at its `ux-flow.md` or `decisions.md` and note potential overlaps or conflicts in **Solutions and constraints in the request** (or raise them in step 3) so two designs don't collide on the same screen.

**Current UI baseline (optional):** if the designer shared a screenshot or Figma link of the existing screen (or `status.md` already has a Figma asset), inspect it (`<plugin>/shared/figma.md` for Figma links; record any new Figma link with `workbench.py link`) and note the existing layout skeleton, entry points, visible controls, and interface labels. Screenshots and Figma frames anchor the visual UI structure; they never replace Technical Library citations for product rules or limits. If the requirement modifies an existing surface and no screen was shared, you may invite an optional screenshot or Figma link in step 3 without blocking progress.

Also note the search terms for internal discussions: the requirement name (and its roadmap row name in `status.md`, if different), 2–5 keywords colleagues would use, and every link in the request, `status.md` (Roadmap, Discussion), and `INPUT.md`.

Done when you have 2–4 research questions whose Technical Library answers could change how you frame the requirement, plus the search terms (and a Current UI baseline summary if a screen was provided).

## 2. Research in parallel: product facts and internal discussions

Run two lines at the same time, each in background agents (a general Agent). Replace `<plugin>` and `<workspace>` with their absolute paths.

**Line A, product facts.** One agent per research question, with this task:

> Research <question> in the Zoom Technical Library. First read `<plugin>/shared/technical-library.md` for access and citation rules, then use `<workspace>/product-packs/<slug>/index.md` (if it exists) to find entry pages. Return one conclusion and a direct source-page link per line. The linked page must support the conclusion. If nothing is found, say "Not found" and list the pages checked. Do not infer facts or edit files. Respond in <the language set in personal/profile.md>.

**Line B, internal discussions.** One agent, with this task:

> Find internal Zoom discussions about the requirement "<name>" (also called <other names>; keywords: <keywords>; links: <links>). Search from <start date> to today, timezone <timezone>. First read `<plugin>/shared/zoom-discussions.md` and follow it exactly: tools, window, the three groups to return, and the rules for each line. Read only: do not send messages, edit Zoom content, or edit files. Respond in <the language set in personal/profile.md>.

For a first search the start date is 3 months before today (`zoom-discussions.md`, Window).

Wait for every agent to return, then check:

- Each line A conclusion has a supporting Technical Library link; mark unfound facts as unconfirmed.
- Each line B line has a source link and a date. Product behavior that line B saw only in Zoom stays out of product facts: check it in the Technical Library (dispatch a line A agent if needed); until a page supports it, it is "Unconfirmed (only seen in …)".
- If line B returns "Zoom not connected", tell the designer in one sentence that internal discussions were skipped because the Zoom connector is not connected, and continue with line A only.

Use both lines to decide what the user needs to answer before entering step 3.

For line B's `Review feedback` points from meetings and chats, use `<plugin>/shared/review-feedback.md` to add them as `To confirm` on this requirement. Do the same when checking new discussions for an existing requirement. Keep settled constraints on the Pause 1 path.

Done when each research question has a sourced conclusion or an explicit "Not found", line B has returned or been skipped, and the findings have shaped the questions for the user.

## 3. Grill the user

After the first research round, invoke `grilling`. Treat verified findings and line B's settled constraints as known; don't ask about them again, but say which constraints you are taking as given so the designer can object. Ask line B's open questions as grilling questions, with who holds which view. Then clarify, for each job the requirement serves, what the job story and the four parts in step 4 need: the role, the trigger, the task and the outcome or decision it leads to; who does it today, how, and where they get stuck; what they worry about and how that changes what they do; and how they judge it done. Also settle which requirements are necessary outcomes versus solutions brought with the request, and which jobs this design must solve (Must) and which it may also solve (Should). If a new factual question appears during grilling, dispatch an agent to investigate it; look up available facts yourself before asking the user.

Done when the `grilling` frontier is empty. Record the outcome in `discovery.md`; the user confirms the file rather than confirming the interview separately.

## 4. Write discovery.md

Write in the language set in `personal/profile.md`. Use these sections as a guide and translate their headings into the output language:

- **Original request:** preserve the user's wording or source link.
- **Problem:** one sentence from the user's perspective, without a solution: what the jobs below have in common. When the jobs belong to different roles, write it for the role of the Must jobs.
- **Jobs to be done:** one entry per job, numbered J1, J2, … so later files can cite them. Start each heading with its priority: **Must** (this design must solve it) or **Should** (this design may also solve it). List Must jobs first. Each entry has:
  - *Job story:* "As a [role], when [trigger], I want to [task], so that [outcome or decision]." No interface or solution in it.
  - *How it's done today:* who does it, with what method or workaround, and the step where they most often get stuck. Each product fact links its Technical Library page or is marked unconfirmed; workarounds learned from the user or from Zoom name their source and are not written as product facts.
  - *Threat:* what the user worries about and how that worry changes what they do, and so what the design must also show or allow. Example: a supervisor fears mistaking a holiday wait-time swing for a staffing problem, so they go back to the raw report to check; the design must show the time range and the comparison baseline, not only flag the anomaly.
  - *Success criteria:* how the user judges the job done, written as outcomes someone can observe or verify.
  - *Delight:* optional; a design opportunity beyond the job. Example: once an anomaly is confirmed, the supervisor drops a sourced summary straight into the weekly meeting deck instead of rebuilding the chart. If research shows the user must deliver it anyway, it belongs in the job story or success criteria instead.
  When a part is not known yet, write "Unknown" and add the question under Unconfirmed; don't fill it with guesses.
  Write a separate job only when the situation or the intended outcome differs in substance; a different screen or step is not a new job.
- **Solutions and constraints in the request:** each solution that came with the request and the outcome it is meant to achieve (which job), plus only the constraints that could rule out a design option. Proposed solutions appear only here.
- **Current UI baseline:** *(optional; omit if greenfield or no screen was provided)* link to the existing Figma frame or reference to the supplied screenshot(s), plus a brief summary of the current entry point, layout skeleton, visible controls, and labels. Keep backend rules and limits out of this section unless verified in Technical Library.
- **Internal discussion:** what colleagues said in Zoom, from line B. Start with the line `Internal discussion checked through: YYYY-MM-DD` (today). Three groups, each line with a source link and date:
  - *Settled constraints:* who decided what. These are written to `decisions.md` after Pause 1.
  - *Open questions:* what is still debated and how grilling resolved it, or that it stays open.
  - *People and materials:* who is involved and what to open.
  If Zoom was not connected, write one line saying internal discussions were not checked.
- **Unconfirmed:** who can answer each open fact and whether it blocks design. Include product behavior seen only in Zoom, marked "Unconfirmed (only seen in …)".

For the solutions and constraints in the request, apply "Decompose constraints" from `<plugin>/shared/methods/first-principles-ux.md`: translate an external requirement into the outcome it needs before accepting its proposed interface.

Review the document before finishing:

- Omit empty sections and filler; Delight may be left out. Keep it short: a few screens at most.
- A reader should not need to return to the original request.
- Keep proposed solutions only in the solutions-and-constraints section; job stories name no interface.
- Every job has a priority, and at least one is Must. Every success criterion can be observed or verified.
- Link every product fact or mark it unconfirmed.
- Product facts (in How it's done today and in the solutions and constraints) cite only Technical Library pages; nothing seen only in a meeting, chat, or doc is written as a product fact.

## Pause 1

Tell the user that `discovery.md` is ready and Design comes next, then wait for confirmation. If an unconfirmed item can only be answered by a PM or engineer, offer to use `to-questionnaire` and save the questionnaire in this requirement folder.

After confirmation, write the settled constraints to the requirement's `decisions.md`, then read [design.md](design.md).

**Writing settled constraints.** Confirming `discovery.md` confirms its list of settled constraints; write only the ones still in the confirmed file. Follow `<plugin>/rules/record-keeping.md` section 6 and the decision format in `<plugin>/rules/formats.md`:

- Create `decisions.md` with its header if missing. Before adding one, search the file for the same decision (a meeting follow-up or morning brief may have recorded it from the same source); if it exists, add only new details to that entry with a date.
- One entry per constraint, dated the day it was decided: Decided by, Source (the link from line B), Points, Impact (what it constrains in the design), `- Status: Not in design yet`, and `- Update: YYYY-MM-DD · design-brain discovery · recorded from discovery.md`.
- If it overturns an older entry, mark the older one per section 6; never delete it.
- Then regenerate the dashboard: `python3 "<plugin>/scripts/build-dashboard.py" --root .`. If either step fails, tell the designer why and continue.
