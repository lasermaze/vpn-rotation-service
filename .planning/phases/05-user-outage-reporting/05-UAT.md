---
status: testing
phase: 05-user-outage-reporting
source: [05-user-outage-reporting-01-SUMMARY.md, 05-user-outage-reporting-02-SUMMARY.md]
started: 2026-03-04T00:00:00Z
updated: 2026-03-04T00:00:00Z
---

## Current Test

number: 1
name: /report accessible to regular users
expected: |
  Send /report as a registered non-admin user. The bot replies with a confirmation prompt
  and two inline buttons: "Yes, rotate now" and "Cancel". No rotation starts yet.
awaiting: user response

## Tests

### 1. /report accessible to regular users
expected: Send /report as a registered non-admin user. Bot replies with a prompt and Yes/Cancel inline keyboard buttons. No rotation starts yet.
result: [pending]

### 2. Cancel aborts rotation
expected: Tap "Cancel" on the /report prompt. Bot edits the message to "Cancelled. No changes made." No rotation begins, no in-progress message sent to any user.
result: [pending]

### 3. Confirm triggers in-progress broadcast
expected: Tap "Yes, rotate now" on the /report prompt. All registered users (including admin) receive a "Rotation in progress" message before provisioning starts. The prompt message is edited to reflect the confirmed state.
result: [pending]

### 4. Rotation completes with vless:// broadcast
expected: After confirming via /report and rotation completes, all registered users receive a new vless:// connection link (same as after admin /rotate).
result: [pending]

### 5. Admin /rotate still works (regression)
expected: Admin sends /rotate. Bot still responds with "Rotation started…" and completes with a vless:// broadcast. The /report refactor did not break the existing admin flow.
result: [pending]

## Summary

total: 5
passed: 0
issues: 0
pending: 5
skipped: 0

## Gaps

[none yet]
