# Terminology Guidance for AI bot

Rules for word choice, grouped by priority: hard rules (never/always) first, then restricted terms (need a specific correct sense), then near-synonym disambiguation, then a glossary for terms not covered above.

---

## 1. Never use these terms

| Do not use | Use instead | Why |
|---|---|---|
| application | app | "App" is more modern and equally well understood. |
| call center | contact center | "Call center" implies voice-only; the Zoom product/concept covers voice + digital channels. |
| AI feature | the specific capability, package, or plan name | Same reasoning as "feature." |
| Log in | sign in | Standardized on "sign in" across all products. |

---

## 2. Deprecated terms (never use, even in explanatory text)

| Deprecated term | Use instead |
|---|---|
| AI Companion | ZoomMate (not a 1:1 swap — see notes below) / "AI chat" (chat side panel) / "AI" (in Settings contexts) |
| Companion mode | *(retired; if describing the underlying concept, refer to "connected device")* |
| continuous meeting chat | in-meeting chat (or "meeting chat") |

**"AI Companion" is not interchangeable with ZoomMate.** Map by context:
- "AI Companion panel" → "AI chat panels"
- "AI Companion smart assistant" → "AI chat"
- "Open/Start AI Companion" (chat side panel) → "Open AI chat" (sentence case)
- In Settings menus specifically: "AI Companion" → "AI" (not "Zoom AI" or "AI features")

---

## 3. Restricted terms (use only in the defined sense)

| Term | Category | Correct sense | Rule / caution |
|---|---|---|---|
| agent | Legal | Any entity — human or AI — that performs actions or helps a person reach a goal. | Use the bare word only when a value/property can include *both* human and AI agents (mainly Contact Center). |
| AI agent | Legal | Any agentic AI that performs actions or helps a person reach a goal. | For agentic AI specifically, say "AI agent" (general) or "virtual agent" (Zoom Virtual Agent specifically).
| AI / Zoom AI | Legal | AI = the general quality/use of artificial intelligence, not a stand-in for a specific product. Zoom AI = grouping term for Zoom-specific AI features. | Use "Zoom AI" when grouping Zoom features (especially if 3rd-party AI is also present); use "AI in Zoom Workplace" in marketing copy covering multiple AI features. |
| cloud recording | Legal | The specific feature of saving a recording to the Zoom cloud. | Don't conflate with "recording" (the resulting object itself). |
| generate | Legal | To auto-produce content/output via an AI model from a prompt, without manual creation. | Never implies AI on its own — must be paired with a visual/verbal AI signifier (e.g., sparkle icon, AI product name). |
| record | Legal | To capture real audio/video for later access. | Jurisdictional consent sensitivity. Only use when actual audio/video is captured — if only words/text are captured, use "transcribe." |
| transcribe | Legal | To convert spoken words/audio into written text (no audio/video retained as the primary artifact). | Same jurisdictional sensitivity as "record." Keep the record/transcribe distinction precise. |
| AI chat | Contextual | The specific sidebar for conversing with Zoom AI. | Don't use generically for "chatting with AI." |
| alternative host | Contextual | Can **start** the meeting. | Distinct from co-host, which cannot. Don't use interchangeably. |
| channel | Contextual | Persistent, topic-based, discoverable team/project space in Zoom Chat. | Not a single meeting's chat ("meeting chat") or a private group ("group chat"). |
| co-host | Contextual | **Cannot start** a webinar. | Distinct from alternative host, which can. |
| credits | Contextual | — | Prefer the specific type ("AI credits") first; drop to generic "credits" only after AI credits is already established and space is limited. |
| group chat | Contextual | Created directly in Zoom Chat. | Use "meeting chat" instead if the chat originated inside a meeting and lives on the meeting chat tab. |
| invitee | Contextual | The meeting object as it appears on a calendar. | Not a general synonym for participant/attendee — doesn't apply once someone has joined. |
| language interpretation | Contextual | Alias for "Interpretation." | Content design prefers "interpretation" (shorter) except where ambiguity requires the fuller phrase; stay consistent within one document. |
| page | Contextual | — | Avoid where possible — doesn't translate consistently across web, desktop client, and mobile. |
| team (Contact Center) | Contextual | — | Working term, treat cautiously. Capitalize only when referring specifically to the Teams page in Contact Center. |
| user | Contextual | Someone inside the org whose Zoom instance an admin manages. | People outside that instance are "a person"/"people," not "users." |
| virtual agent | Contextual | Agentic AI entity built specifically with Zoom Virtual Agent (ZVA). | Not a general synonym for "AI agent" — see §4. |

---

## 4. Word-choice rules for near-synonyms

**Creating / adding content**
- **create** → making something entirely new (exception: containers like rows/folders use "add").
- **add** → increasing a count, or attaching something from elsewhere.
- **generate** → committing to run an AI prompt to produce output (must be paired with an AI signifier — see §3).
- **save** → use after create/add/generate if the user needs to persist the result.
- AI nuance: if the user clicks "create" then enters a prompt, use "generate" for running it. If they jump straight to a prompt with no separate "create" step, just use "generate."

**Messaging**
- **chat** (noun) → the container/conversation itself.
- **message** (noun) → one individual unit of communication inside a chat.
- **thread** (noun) → a message plus its replies.
- **reply** (noun, generally not verb) → a response that creates/extends a thread.
- **send** (verb) → transmitting a message.
- **add** (verb) → posting a reply ("add a reply," not "send a reply").

**Sharing / visibility**
- **share** (verb) → giving/showing something to someone else, especially something collaborative (doc, file, screen), regardless of current permissions state.
- **show** (verb) → making something visible to the user themself (an option, a UI element) — not to another person.
- **send** vs. **share** → "send" for chat-object actions (messages); "share" for collaborative objects (docs, files, screens).
- **screen sharing** (noun) / **share screen** (verb) / **shared screen** (the active content being shown) — keep distinct.

**Recording / capturing speech**
- **record** → capturing actual audio and/or video.
- **transcribe** → converting spoken words into text only (no audio/video captured as the deliverable).
- **transcription** (the feature/resulting object) vs. **transcribe** (the action) vs. **transcript** (the object) — don't interchange.
- **cloud recording** (saving to Zoom's cloud) vs. **recording** (the resulting object).

**Moving an experience between devices**
- **transfer** → moving an entire experience (e.g., a meeting) from one place/device to another.
- **join** → a new device enters with full permissions.
- **connect** → a new device enters with limited permissions (e.g., no audio/video join capability).

**People/roles in a meeting** (progression of specificity)
- **invitee** → someone invited (calendar object only, before the meeting starts).
- **participant** → an invitee who has joined the meeting (the default role for most attendees).
- **attendee** → in webinars/events specifically, a view-only role (host may enable chat/Q&A). Use "participant" instead if the person can share audio/video/screen.
- **host** → the functional owner of a meeting, with full in-meeting controls (as allowed by admin settings).
- **co-host** → some hosting duties, but cannot start a webinar.
- **alternative host** → host-equivalent permissions, and *can* start the meeting/webinar.
- **owner** vs. **creator** → creator is fixed metadata (who originally made something); owner is the current primary manager and can change over time. One person can be both.

**Contact Center roles**
- **agent** → umbrella term for human or AI (see §3 legal caution).
- **human agent** → a human contact-center operative. In awkward phrasing, "team member" is a softer general alternative.
- **AI agent** → an agentic AI entity that reasons and acts independently toward a goal; the general term outside Zoom Virtual Agent.
- **virtual agent** → an agentic AI entity specifically built with Zoom Virtual Agent (ZVA).
- **team member** → a human agent or supervisor on a Contact Center team; usable more casually than "human agent."

**Folders vs. collections vs. sources** (Engage/library contexts)
- **folder** → hierarchical, exclusive storage location for a file (a file lives in one folder).
- **collection** → non-exclusive grouping for organization; the same item can belong to multiple collections.
- **source** → where an item originally came from (distinct from where it's currently organized).

---

## 5. Branded terms (always use exact form)

| Term | Rule |
|---|---|
| Zoom Chat | Always write out in full for the product. ("A chat" — lowercase, no "Zoom" — refers to a specific conversation instance, not the product.) |
| Zoom Rooms | Proper noun, always capitalized, for the product. Lowercase "room(s)" for a generic physical room. |
| ZoomMate | Zoom's full-screen AI experience (meeting prep, drafting, catch-up, etc.), available on the ZoomMate plan. Not a 1:1 replacement for deprecated "AI Companion." If it's a *metered* AI capability drawing on AI credits, call it ZoomMate; if unmetered, it's more likely just "AI." |

---

## 6. Glossary — Terms With definitions not covered above

| Term | Definition | Note |
|---|---|---|
| 1:1 chat | A direct chat between two people. | Can occur within a meeting; still labeled 1:1 chat (tagged with the meeting). |
| admin | A role for administering an account/org. | Use "admin," not "administrator" (too formal). |
| address book | A list of contacts organized into units (name, email, phone, location). | Contact Center term. |
| ad hoc call recording | A call/video recording manually started and stopped by the user (vs. automatic). | Admins can control at account or per-queue level. |
| AI credits | Zoom's currency for AI computation usage. | Preferred over generic "credits" (see §3). |
| Annotate | Adding drawings/text/marks over a shared screen or whiteboard during a meeting. | Both presenter and viewers can annotate. |
| asset | Catch-all term for a reusable non-code file (image, video, audio) stored in an app or library. | |
| breakout room | A sub-session split from a main meeting; host can assign automatically, manually, or via self-selection. | Up to 100 rooms per meeting. |
| chat | An instance of messaging — 1:1, group, channel, or meeting-based. | Use "Zoom Chat" for the product; "chat" for the container/general ability. |
| Chat etiquette policy | Admin-configured policy that flags/blocks defined keywords or patterns in chat. | Formerly "chat moderation policy." |
| chat etiquette tool | Client-side feature enforcing a chat etiquette policy, entirely on-device. | Formerly "Chat Moderation Tool." |
| closed caption | On-screen text of what's being spoken, typed manually by an assigned participant. | Distinct from automated transcription. |
| contact center / Contact Center | Lowercase: generic industry term for a hub managing customer interactions across channels. Capitalized: the Zoom product. | Use "Zoom Contact Center" on first mention outside the product itself. |
| creator | The user who originally made something (fixed). | Compare "owner" (can change) — see §4. |
| end-to-end encryption (E2EE) | Encrypts meeting content so only participants can access it. | Spell out on first use, then "E2EE" is fine. |
| focus mode | Lets hosts/co-hosts see all participant video while participants can't see each other's video/screens. | Designed with digital-learning use cases in mind. |
| in-meeting chat | Messaging during (and, if enabled, extending around) a specific meeting. | Current standard term; supersedes "continuous meeting chat." |
| Interpretation | Feature letting a host designate participants as interpreters who broadcast real-time translated audio on a language channel. | Up to 20 interpreters per session; also called "language interpretation" (§3). |
| interpreter | A role giving a participant a dedicated audio channel to translate live for a different-language audience. | When referring to "Live AI Interpreter," always spell it out fully. |
| livestream | To cast video in real time to an external service (YouTube, Twitch, Facebook). | |
| meeting ID | A 10–11 digit number identifying a specific or recurring meeting. | |
| mute / unmute | To turn an outgoing audio device off / on. | |
| owner | The current primary manager of something (often, but not always, also the creator). | |
| personal meeting ID (PMI) | A permanent 10–11 digit number serving as a user's personal meeting room. | Abbreviate as PMI after first use; avoid using as an in-product acronym per content design guidance. |
| recording | An asset created by capturing real audio/video. | Distinct from "cloud recording" (the save-to-cloud feature). |
| room | A physical meeting space. | Lowercase unless referring to the Zoom Rooms product. |
| scheduling display | The device mounted outside a conference room for reserving it or viewing upcoming meetings. | |
| sign in | Entering a username/password to access a system. | Replaces "log in" (§1). |
| source | Where a file/piece of information originally came from; in AI contexts, an enumerated, linked citation. | |
| thread | A series of replies on a message or comment. | |
| translation | A transcript of spoken words converted from a source language into a target language. | Refers to the written artifact in Zoom's usage. |
| VoIP | Acronym for "voice over internet protocol." | Never spell it out — the acronym is the recognized form. |

---

## 7. How the bot should apply this document

1. **Check §1 and §2 first.** If a candidate word is banned or deprecated, substitute immediately — never output it, even in explanatory or comparative text.
2. **Check §3.** If the term is restricted, use it only in its defined sense, applying its Category rule (Legal = precise/consent-sensitive meaning; Contextual = condition-dependent choice).
3. **Apply §4 to disambiguate near-synonyms** (create/add/generate, send/share/show, record/transcribe, host/co-host/alternative host, agent variants, etc.) rather than treating them as interchangeable.
4. **Apply §5 formatting exactly** for branded terms (capitalization, "Zoom" prefix on first use, etc.).
5. **Use §6 as a lookup glossary** for definitions and usage notes on otherwise-safe terms not already covered in §1–§5.
6. When a term isn't in this document at all, default to plain, unambiguous language rather than inventing new terminology.