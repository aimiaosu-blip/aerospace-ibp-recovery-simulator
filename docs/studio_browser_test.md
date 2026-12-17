# Interactive platform browser acceptance — 2026-12-17

Environment: Chrome, local HTTP service at `http://127.0.0.1:8765`, synthetic demo inputs. Tests performed through visible webpage controls (not direct API calls).

|Case|Observed result|
|---|---|
|Run default demand-upside scenario|Draft saved; revenue 1,842,000; profit 880,500; ending backlog displayed as 382|
|Submit → reviewer approve → lock|All state transitions persisted; audit records author and reviewer|
|Reload page|Locked scenario remains in saved-version list|
|Create capacity-downside scenario (0.8×)|New Draft; revenue 1,629,000; profit 774,000; ending backlog 700|
|Compare against locked upside|Revenue difference −213,000; profit difference −106,500; cash-flow difference −160,050|
|Missing actuals at cutoff 4|Visible missing-actual error; previous scenario remains selected; no new saved version|
|Filter BERLIN / PUMP|Downside revenue 750,400; profit 361,400; backlog 116|
|Submit downside and reject as reviewer|Rejected status and audit event persisted; reviewer cannot edit scenario fields/run simulations|
|Visual inspection|Desktop layout rendered with scenario editor, version list, financial cards and monthly table|

Browser console showed unrelated Zotero extension connection errors; no application JavaScript exception was observed in the inspected logs. Mobile layout and multi-browser coverage are not claimed.

Automated validation: 56 tests passed locally, including six real HTTP integration tests. JavaScript syntax check passed. Local roles remain a demonstration, not authentication. UI cash and unit amounts are rounded for display; model output retains full precision.
