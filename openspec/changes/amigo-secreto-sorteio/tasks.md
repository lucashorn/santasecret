## 1. Setup and Authentication

- [x] 1.1 Create the project skeleton for the admin interface and file-based data layer
- [x] 1.2 Add default login flow with admin/admin credentials for initial access
- [x] 1.3 Define app config files and paths for participants, draw output, and logs

## 2. Participant Management

- [x] 2.1 Build the configuration screen for adding, editing, and removing participants
- [x] 2.2 Validate name and phone fields before saving to the JSON file
- [x] 2.3 Persist participant data atomically and load it back into the admin view

## 3. Secret-Santa Draw Engine

- [x] 3.1 Implement the random pairing algorithm with no self-assignment
- [x] 3.2 Reject invalid runs when the participant list is insufficient
- [x] 3.3 Save the assignment result to a dedicated draw file for dispatch

## 4. WhatsApp Automation

- [x] 4.1 Create the Chromium flow that opens the browser and reaches WhatsApp Web
- [x] 4.2 Implement contact search and lookup logic using the device contact network
- [x] 4.3 Add fallback behavior for unavailable contacts and manual direct-send paths
- [x] 4.4 Add randomized delays between messages and log each send attempt

## Anti-blocking protections for the WhatsApp number

- [x] Randomized delay between sends to reduce the appearance of mass automation
- [x] Explicit login/QR check before search and send operations begin
- [x] Sequential workflow so each step waits for the previous one instead of firing all at once
- [x] Logs every attempt with status, reason, and timestamp for review
- [ ] Real-account live validation in the user's actual WhatsApp session before broad production use
- [ ] Additional safety guardrails for very large groups (rate-limiting per batch, manual approval for each chunk, and a hard stop if WhatsApp demands verification)

## 5. Validation and Rollout

- [x] 5.1 Run a dry run with a test group to validate the full flow without live sending
- [x] 5.2 Confirm the final assignment output and review any failed contacts
- [ ] 5.3 Prepare a user checklist for safe execution of the live dispatch

> Status note: the functional core is implemented and tested locally. The only remaining caution is the live WhatsApp environment itself: the browser must be already authenticated, and each large real batch should still be treated as a controlled, human-verified run to minimize the risk of temporary blocking.
