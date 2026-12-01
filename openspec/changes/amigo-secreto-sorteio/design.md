## Context

The project needs a lightweight admin flow for secret-santa management, with persistent config, deterministic draw logic, and browser-based WhatsApp dispatch. The current state is a manual process with local files, no persistent app state, and no automation guardrails. See proposal.md.

## Goals / Non-Goals

**Goals:**
- Provide a simple admin interface for participant setup.
- Store participant data in JSON files and keep draw results reproducible.
- Generate valid participant pairings without self-assignment.
- Dispatch messages through WhatsApp Web using browser automation.
- Add delays and fallback logic to reduce automation detection risks.

**Non-Goals:**
- Building a full SaaS or multi-user system.
- Persistent database storage or external integrations beyond local files and Chromium.
- Guaranteeing WhatsApp compliance beyond responsible human-like behavior and explicit user control.

## Decisions

### 1. Local JSON files as the persistence layer
The application will keep participant and draw data in JSON files instead of a database. This keeps the project simple, portable, and suitable for a quick admin tool that can run locally without a complex backend.

**Alternatives considered:** SQLite or a simple API server. Both add operational complexity and are unnecessary for a single-user admin workflow.

### 2. Browser automation through Chromium for WhatsApp dispatch
The dispatch step will use Chromium to open the WhatsApp Web experience and interact with the page as a real user would. This addresses the requirement to avoid direct URL-based contact navigation while still using real browser flows for contact search and message sending.

**Alternatives considered:** direct URL composition or third-party libraries. Direct URL-based contact access is explicitly ruled out, and browser automation provides the best way to operate within the normal user flow while retaining manual control over contact lookups.

### 3. Randomized delays between sends
The message loop will wait between 20 seconds and 90 seconds between outgoing messages, randomizing each interval. This reduces the risk of platform detection by simulating human pacing.

**Alternatives considered:** fixed intervals or burst sending. Fixed timing is more detectable; burst sends are more likely to trigger rate protections.

### 4. Admin-only configuration with default credentials
The config screen will be protected by an initial login with admin/admin to simplify setup and onboarding. This keeps the admin route explicit without introducing a complex identity layer at the first iteration.

**Alternatives considered:** no login or a password file. A login is required to protect the participant list and keep the app usable as a focused local tool.

### 5. Contact search and fallback flow
The automation will prioritize searching the active contact network and, if the target cannot be found, will fall back to a direct send path to the user’s own number or a known safe destination. This preserves message delivery while keeping the interaction centered on the browser flow.

**Alternatives considered:** hard failure on every missing contact. Failing early would stop the full batch; a controlled fallback is more robust for real-world use.

## Risks / Trade-offs

- [WhatsApp platform changes] → Mitigation: Keep browser selectors resilient and prefer user-driven flows with as little DOM coupling as possible.
- [Contact discovery mismatch] → Mitigation: Add a fallback path and record any unsuccessful contact match for manual review.
- [Automation detection] → Mitigation: Use random delays, human-like pauses, and avoid aggressive repeated actions.
- [JSON file corruption] → Mitigation: Write atomic updates and keep a backup copy before overwriting the participant file.

## Migration Plan

1. Bootstrap the admin web screen and default credential checks.
2. Add the participant JSON persistence and list validator.
3. Implement the draw engine and write assignments to the output file.
4. Add the WhasApp Web automation steps and contact lookup logic.
5. Validate the end-to-end flow in a controlled dry run before making live messages.

## Open Questions

- Should the final deployment target be a local browser app or a minimal server-backed UI?
- Are the phone numbers stored in international format or local format for contact matching?
- Should the project log every dispatch attempt and result in a separate audit file?

