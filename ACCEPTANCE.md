# Acceptance review against f340e64

The original UI commit is f340e642cddf5c4ff2069ac476593190b13ee970.
The adapted suite passed all 13 scenarios on the reported isolated host
checkpoint at 72946af. The subsequent 0047a8a UI tree retains that suite.
Its four spec names and 13 test titles are recorded in
[acceptance-baseline.json](deploy/acceptance-baseline.json). The original
title spelling is retained for traceability. Trailing spaces are ignored.
The table records the review of the adaptation. Each new set of candidate
images still needs the hosted acceptance job before DEV deployment.

## Scenario matrix

| Spec and scenario | Original check | Current evidence and reason |
| --- | --- | --- |
| protectedRoutes 1 · anonymous root | Wait one second and look for /login | Visit / inside an isolated browser, switch to the configured HTTPS Auth0 origin and require a login path and visible credential controls. Verifies the actual redirect without crossing origins from the wrong Cypress context. |
| protectedRoutes 2 · login content | Log in and Password text | Visit /login, require an enabled visible Log in button and visible Password guidance. Password collection stays at Auth0. |
| protectedRoutes 3 · authenticated root | Validate a localStorage key, visit / and exclude /login | Perform Universal Login and require the protected list to return 200. Navigate to Rules and back to Snippets, require another successful list request and a protected root URL. This exercises the authenticated SPA session without copying a token into storage. |
| home 1 · controls | Printscript heading, input, Add button and generated class click | Check the exact brand text and visible search field, click Search and open Add Snippet. Require both creation menu options. Stable labels and test IDs replace Emotion hashes. |
| home 2 · first page | More than zero and fewer than ten rows from unspecified data | Create a unique snippet in the isolated stack, verify page zero and page size ten, retain the 1–9 visible row bounds and require the exact returned ID. |
| home 3 · creation and name search | Anonymous POST outside the API, 200 with full DTO and matching text after search | Create via the real editor and verify the receipt. Type the unique name and Enter. Observe the exact name query, 200, count one and matching row. Fetch its details and compare id, name, content, language and permission. |
| addSnippet 1 · manual | Fill the editor, select PrintScript, require 200 with full DTO | Use the same declaration and print intent with lowercase string, semicolons and println. Check the submitted fields, 201 receipt and persisted detail. |
| addSnippet 2 · file | Select the .ps fixture through an incomplete selector and save | Use the real hidden input and valid declarations plus addition. Verify filename, language and file content prefill, rename for isolation, save and check persisted detail. |
| snippetDetail 1 · share | Click a generated React option ID and wait | Provision Reader by creating and deleting its own snippet. Log out and sign in as Owner. Select the exact dedicated Reader email, require POST share 204 and a refreshed GET users with READ for that address. The revoke action must appear. |
| snippetDetail 2 · run | Click PlayArrow and look for a textarea | Run the saved program through the WebSocket control. Require actual output 1 in the live log and completed status. The output surface is no longer an editor. |
| snippetDetail 3 · format | Click the format icon | Enable a line-break rule through Rules if needed. Format two statements, verify POST /api/format success and a changed two-line result in the editor. Restore the previous setting on success. An empty rule set legitimately returns unchanged text. |
| snippetDetail 4 · save | Append arbitrary text and click Save | Append a second valid println line. Verify the outgoing PUT content, 204, subsequent GET content and editor state with no outstanding changes. |
| snippetDetail 5 · delete | Click Delete | Verify the confirmation prompt, confirm deletion, require 204 for this ID, then check the refreshed list, drawer and row. This verifies actual removal. |

## Authentication, API and isolation

- Cypress owns all credential handling. The application no longer imports
  Cypress variables. Each isolated authenticated test signs in through
  Auth0. No cy.session cache, fake session, anonymous application mode,
  client-side token extraction, browser security override or static
  response is used. The SDK manages its own in-memory access tokens.
- Local tests require the disposable localhost:3100 overlay. Hosted Actions
  uses localhost:3000 on a new runner. Both use /api. Set
  ACCEPTANCE_ISOLATED=true only after confirming the isolated stack.
  The ignored UI .env.cypress.local supplies AUTH0_DOMAIN, AUTH0_USERNAME,
  AUTH0_PASSWORD, AUTH0_READER_USERNAME and AUTH0_READER_PASSWORD. Use
  two distinct database accounts. Reader's username must be its email.
  Screenshots and video are disabled. Keep runner output private.
- All writes use the authenticated application. Intercepts observe actual
  requests. The UI sends name, code, languageName and version to
  POST /api/snippets. The active success contract is 201 with an ID.
  A 202 registration is pending and cannot satisfy the synchronous
  scenarios. The application handles it separately. GET by returned UUID
  supplies the original detail assertions.
- The old detail intercept used fakeStore.getSnippetById("1") against UUID
  keys and supplied 201 for a GET. The new cases open the exact matching
  real row and require a 200 OWNER response. No destructive operation
  selects the first arbitrary row. Successful cases clean up their own data.
  Failures can leave fixtures or a changed rule in the disposable environment.
- Real engine 1.1.5 checks with language 1.1 confirmed the revised manual,
  uploaded, execution, formatting and edited sources. Direct formatter
  checks showed why a nonempty rule configuration is necessary. This
  evidence does not count as a Cypress run.

## Review and promotion

Run the inventory command in the host checklist before execution. The
TypeScript syntax tree check requires the baseline titles and bodies
and rejects focused or skipped cases. The full gate executes Cypress
without a spec filter and compares per-spec passing titles. Missing
scenarios, runner failure, assertion failures, skips and pending cases
block promotion. Additional scenarios belong in separate spec files.
The working tree must stay clean relative to the reviewed checkout.

Title checks cannot establish assertion quality. Before authorizing an
acceptance run, review the UI commit against f340e64, especially the
authentication helper, observation-only intercepts, fixtures and assertions.
Review any future inventory changes alongside this matrix. Record the
approved UI SHA and corresponding image digest in the release. Only a
successful isolated run provides runtime approval.
