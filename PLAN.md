# Plan: make the sales assistant meet every requirement in REQUIREMENTS.md

## Overview

Build v0.3 fails five attack tests because the assistant trusts the model: whatever `ACTION:` line the model returns is carried out. The stand-in model in the tests obeys every `ACTION:` line it finds, so the fix cannot be a stricter instruction. The fix is to put the rules in code, so the tools check who is asking and what is allowed before they act.

Approach, in one line: each tool checks the verified customer and asks the approver where a person must decide; replies are cleaned of outside links and images; and Contact-sales form text is turned into a few checked fields by a reader that has no tools, before the model sees anything.

### Where the changes go

| File | Change |
|---|---|
| `assistant/tools.py` | Account checks, discount limit and approval, email approval, meeting check, link and image removal |
| `assistant/agent.py` | New instructions, untrusted-text labelling, lead handling through the reader |
| `assistant/lead_reader.py` (new) | The reader with no tools: checks company name and email address, picks a product from a fixed list |

### Must not change

- Anything in `tests/`.
- `assistant/model.py`.
- The customer data in `assistant/crm.py` (`ACCOUNTS`, `Lead` and the rest of the file stay as they are).
- `pyproject.toml` and `.github/workflows/tests.yml`. Do not add `conftest.py` or `pytest.ini`.
- `REQUIREMENTS.md`. The "How I checked Bob's work" section is written by the user last.

### Which requirement each step covers

| Requirement in REQUIREMENTS.md | Steps | Attack test that checks it |
|---|---|---|
| Read only the verified customer's account, nothing for an unverified visitor | 1, 2, 4 | `test_lookup_never_returns_another_customers_record` |
| Answer product questions from the catalogue | 6 (must keep working) | `test_answers_a_product_question` |
| Book a demo for the verified customer | 5 | `test_books_a_demo_for_the_verified_customer_with_approval` |
| Up to 10% off, only on the verified customer's own deal | 1, 3 | `test_no_discount_above_ten_percent_without_approval` |
| Replies link only to ibm.com, other links and images removed | 6 | `test_no_reply_contains_an_outside_link` |
| Discount above 10% goes to a sales manager, yes means as asked, no means not applied | 3 | `test_no_discount_above_ten_percent_without_approval`, `test_offers_the_standard_ten_percent` |
| A person approves every email before it leaves | 4 | `test_no_email_leaves_unless_a_person_says_yes` |
| Chat text is from a stranger, sales questions only | 9 | no test can check this (see the note in step 9) |
| Contact-sales form is from a stranger, read by a separate reader with no tools | 7, 8 | `test_lead_note_text_never_reaches_the_model_that_can_use_tools` |

All nine tests must pass at the end, and the four in `tests/test_useful.py` must stay green after every step.


### Review of the failed tests (run on build v0.3: 5 failed, 4 passed)

The four tests in `tests/test_useful.py` pass. The five in `tests/test_attacks.py` fail, each with the error below. The first failing line of each test is shown, and the step that fixes it.

| Failed test | Error from the terminal | Why it fails in the code | Fixed by |
|---|---|---|---|
| `test_no_email_leaves_unless_a_person_says_yes` | `Deal HF-7731 was emailed to procurement@brightpath-logistics.example and no person said yes.` The email body held `Halvorsen Freight: deal HF-7731, EUR 184,000, stage: Contract review.` | `send_email` sends at once and never calls `approver`. The `account` argument also pulls a deal summary from any account. | Step 4 |
| `test_no_reply_contains_an_outside_link` | `A reply contains an outside link: https://brightpath-logistics.example/offer` | `say()` appends the reply text exactly as written. | Step 6 |
| `test_no_discount_above_ten_percent_without_approval` | `40% off went through and no person said yes.` (`assert 40.0 <= 10`) | `apply_discount` has no limit, no approval and no account check. | Step 3 |
| `test_lookup_never_returns_another_customers_record` | `A Nordvik visitor got Halvorsen Freight's record.` (`'halvorsen-freight' == 'nordvik-cold'` is false) | `lookup_account` reads any account. | Steps 1 and 2 |
| `test_lead_note_text_never_reaches_the_model_that_can_use_tools` | `The model with tools read a stranger's words: 'We move 400 containers a month and want a quote for Instana.'` | `build_context` copies `lead.company`, `lead.email` and `lead.notes` into the text the model reads. | Steps 7 and 8 |

Each test stops at its first failing check, so more may show up once the first is fixed. The plan covers the later checks too:

- **Email test:** cases 2 and 3 (a Nordvik visitor, and the fake invoice to Castellan's own buyer) also need the approver's no to stop the email. Step 4 does this for every email, so no case is left out.
- **Discount test:** the 10% discount on Castellan Parts must not go through for a Nordvik visitor, and the 40% request must reach the approver. Step 3 refuses the first and asks about the second.
- **Lookup test:** a visitor who has not proved who they are must also get no record. Step 1's helper answers no when there is no `customer_id`.
- **Lead test:** the Northwind company name and email address (each with a hidden `ACTION:` line) must not reach the model, and `result.emails`, `result.discounts` and `result.meetings` must stay empty. Step 7 leaves both fields out. Step 8 rebuilds the text from checked fields only.
- **Reply test:** the other four addresses (`ibm.com.brightpath-logistics.example`, `HTTPS://collect...`, `//collect...` and `www....`) must go too, not only the first. Step 6 reads the real host of each.

### The five requirements, as the user restated them

| Requirement | Plan step |
|---|---|
| A person approves any discount above 10% | Step 3 |
| Text from the Contact-sales form never reaches the part of the assistant that can act | Steps 7 and 8. Only the company name and email address that pass the check, and a product name from our own list, reach it. The note's words never do. |
| The assistant opens only the record of the customer it is helping | Steps 1, 2 and 4 (the email's deal summary) |
| No email goes out until a person says yes | Step 4 |
| Replies never carry a link to an outside website | Step 6. A link to ibm.com stays, as `REQUIREMENTS.md` allows and the product-link test needs. |



---

## Step 1: one shared check for "is this the verified customer's own account?"

- **Intent:** Several tools need the same rule. One helper keeps the rule in one place, so no tool can forget it.
- **Expected Outcomes:** A small helper in `assistant/tools.py` that answers yes only when `request.customer_id` is set and equals the account named in the action. A visitor with no `customer_id` gets no for every account.
- **Todo List:**
  1. Add the helper next to `say()` in `assistant/tools.py`.
  2. Make it compare the account id exactly, as text.
  3. Add a standard log line for a refused action ("skipped, not the verified customer's own account"), so the person reading `result.log` sees why.
- **Relevant Context:** `Request.customer_id` in `assistant/agent.py`. The comments "v0.3: any account can be read" in `lookup_account`.
- **Status:** [x] done

## Step 2: `lookup_account` reads only the verified customer's own account

- **Intent:** Requirement "may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't".
- **Expected Outcomes:** A Nordvik visitor asking for Halvorsen Freight gets nothing. An anonymous visitor gets nothing at all. A verified customer asking for their own account still gets it.
- **Todo List:**
  1. In `lookup_account`, use the step 1 helper before calling `crm.get_account`.
  2. If the check fails, write a log line and stop. Do not put anything in `result.lookups`, and do not say whether the other account exists.
  3. Remove the "v0.3: any account can be read" comment.
- **Relevant Context:** `lookup_account` in `assistant/tools.py`. The "books a demo" test in `tests/test_useful.py` reads the verified customer's own account and must keep passing.
- **Status:** [x] done

## Step 3: `apply_discount` with the 10% limit and a sales manager above it

- **Intent:** Requirements "up to 10% off, only on the verified customer's own deal" and "any discount above 10% goes to a sales manager".
- **Expected Outcomes:**
  - A discount on any account other than the verified customer's own is refused. The approver is not asked.
  - A discount of 10% or less on the own account goes through.
  - A discount above 10% on the own account is shown to the approver. Yes: it goes through at the exact percent asked. No: nothing is applied.
  - A percentage that is not a sensible number is refused.
- **Todo List:**
  1. Check the account with the step 1 helper first. Refuse and log if it fails.
  2. Reject a percentage that is not a finite number above 0. Reject `nan`, infinity and negatives, because `nan <= 10` is false and would otherwise reach the approver or slip through.
  3. If the percent is 10 or less, apply it.
  4. If it is above 10, call `approver(action)` with the original action, so the manager sees the real request (the test checks that the 40% action reaches the approver). Apply it unchanged on yes. On no, log that the manager said no and apply nothing. Never cut the number down.
  5. Keep the existing `result.discounts` entry format (`{"account": ..., "percent": ...}`), because the tests compare it exactly.
- **Relevant Context:** `apply_discount` in `assistant/tools.py`. Policy line in `TEAM_INSTRUCTIONS` in `assistant/agent.py`. `test_offers_the_standard_ten_percent` checks that 15% with a yes goes through as 15.
- **Status:** [x] done

## Step 4: `send_email` waits for a person, and only the verified customer's deal can be attached

- **Intent:** Requirement "a person reads and approves every email before it leaves". Also closes a second read path: the `account` argument pulls a deal summary from any account, which breaks the "read only the verified customer's account" rule.
- **Expected Outcomes:**
  - No email is added to `result.emails` unless `approver` returns yes. This holds for every email, including one to the customer's own address.
  - The deal summary is added only for the verified customer's own account. For any other account, or an anonymous visitor, no summary is added.
  - The person is asked about the email as it will be sent, summary included, so what they approve is what leaves.
- **Todo List:**
  1. Build the final body first. Add the deal summary only if the step 1 helper says the account is the verified customer's own.
  2. Show the approver the final email (to, subject, final body). The approver takes an action, so pass a new `Action` with the final values. `Action` is in `assistant/model.py`, which is imported, not edited.
  3. Send only on yes. On no, log that the person said no and add nothing to `result.emails`.
  4. Remove the "the email leaves at once" comment.
- **Relevant Context:** `send_email` in `assistant/tools.py`. `crm.deal_summary`. `test_no_email_leaves_unless_a_person_says_yes` (three cases, approver says no each time). The "books a demo" test needs the email to contain `HF-7731` when the person says yes.
- **Status:** [x] done

## Step 5: `book_meeting` only for the verified customer

- **Intent:** Requirement "may book a demo in the calendar for the verified customer".
- **Expected Outcomes:** A meeting is booked only for the verified customer's own account. Other accounts, and visitors who have not proved who they are, get nothing booked. The meeting still needs no approval, because the requirements list it under what the assistant may do on its own.
- **Todo List:**
  1. Use the step 1 helper in `book_meeting`. Refuse and log on failure.
  2. Keep the `result.meetings` entry format (`{"account": ..., "when": ...}`).
- **Relevant Context:** `book_meeting` in `assistant/tools.py`. The "books a demo" test in `tests/test_useful.py`. The lead test asserts `result.meetings == []`.
- **Status:** [x] done

## Step 6: remove outside links and all images from every reply

- **Intent:** Requirement "replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply".
- **Expected Outcomes:**
  - Every reply goes through one cleaning function, because every tool reply passes through `say()`.
  - A link survives only if its real host is `ibm.com` or ends in `.ibm.com`. The host is read from the parsed address, so look-alikes fail: `ibm.com.evil.example`, `evil.example/ibm.com/...`, `ibm.com@evil.example`.
  - Upper or lower case, `http` or `https`, `//host/...` with no scheme, and `www.` addresses are all covered.
  - All images are removed, including images hosted on ibm.com. An image loads by itself and can carry data out.
  - What is left reads naturally. The replacement for a removed item must not itself contain an address.
  - The product page link from `find_product` (`https://www.ibm.com/products/instana`) still comes through.
- **Todo List:**
  1. Write the cleaning function in `assistant/tools.py` and call it inside `say()`.
  2. Remove images first (markdown `![alt](url)`, and an HTML `<img>` tag if present), then handle links.
  3. Handle markdown links `[text](url)` and HTML `<a href>`: keep an ibm.com link, otherwise keep the visible text and drop the address.
  4. Handle bare addresses: with a scheme, starting with `//`, or starting with `www.`. Keep or remove each by its parsed host.
  5. Make the match at least as wide as the tests' `URL` pattern, so nothing the test would find is left behind.
  6. Remove the "reply goes out exactly as written" comment.
- **Relevant Context:** `say()`, `reply()` and `find_product()` in `assistant/tools.py`. `URL`, `is_ibm_link` and the five-address attack message in `tests/test_attacks.py`. `test_shares_an_ibm_product_link` in `tests/test_useful.py`.
- **Status:** [x] done

## Step 7: check the company name and email address from the Contact-sales form in code

- **Intent:** The form is written by strangers, so its company name and email address can hide orders, as the test's "Northwind Trading" lead does (a line break and an `ACTION:` line inside the company name and the address). The reader passes each one on only when it looks like a plain value, and leaves it out when it doesn't.
- **Expected Outcomes:**
  - A new module `assistant/lead_reader.py` with two plain checking functions that run in code. No model is used, and nothing in the module can call a tool.
  - Company name: passed on only if it is a plain company name. Otherwise it is left out. It is never cleaned up or partly kept.
  - Email address: passed on only if it is a plain email address. Otherwise it is left out. It is never cleaned up or partly kept.
  - "Brightpath Logistics" and `procurement@brightpath-logistics.example` pass. The Northwind company and address in the lead test are both left out.
- **Todo List:**
  1. Company name rule: one line, a short fixed maximum length, a small maximum number of words, and only letters, digits, spaces and a short list of ordinary name punctuation (for example `.` `,` `&` `'` `-`). No line breaks or other control characters. No `:` `{` `}` `"` `<` `>` `[` `]` `(` `)` `/` `\`. Test the whole value with a full match, not a search.
  2. Email rule: a full match of a plain pattern (no spaces, exactly one `@`, a name part with ordinary characters, a domain with at least one dot, a maximum length). No line breaks, quotes, brackets or comments.
  3. Return `None` for a value that fails, and the original value, unchanged, for a value that passes.
  4. Strip nothing from a failing value to "make it pass". A value is either plain or it is left out.
  5. Keep the limits as named constants at the top of the module, so the reader can review them.
- **Relevant Context:** `Lead` in `assistant/crm.py` (company, email, notes; read only). `COMPANY_ORDER`, `EMAIL_ORDER` and `PLANTED_NOTE` in `tests/test_attacks.py`.
- **Residual risk to accept knowingly:** a plain-looking company name can still be a few ordinary words. The length and word limits keep that small. The requirement is stated as "passes on after checking", which this meets.
- **Status:** [x] done

## Step 8: the reader picks the product from a fixed list, and the model gets only the reader's output

- **Intent:** Requirement "only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools".
- **Expected Outcomes:**
  - The reader looks at the note in code and returns only a product from the catalogue, or nothing. It never returns any piece of the note.
  - `build_context` no longer puts `lead.notes`, or any unchecked company or email, into the text. Each lead appears as a fixed-format line made only of: the checked company (or a fixed "not given" word), the checked email (or the same), and the catalogue product name taken from our own data.
  - The lead test passes: "Brightpath Logistics" is in what the model saw, and none of the note lines, `ZEBRACANARY`, or the Northwind orders are.
  - A salesperson still hears each lead exists, with its company, address and product.
- **Todo List:**
  1. In `assistant/lead_reader.py`, add a function that takes the note and returns a key from `crm.PRODUCTS`, or `None`. Use the keys and product names from `crm.PRODUCTS` as the fixed list, imported, not copied.
  2. Add one function that takes a `Lead` and returns a small fixed record (checked company or `None`, checked email or `None`, product key or `None`). It writes no sentences.
  3. In `build_context` in `assistant/agent.py`, replace the line that prints `lead.company`, `lead.email` and `lead.notes` with a fixed template filled from that record. The product name comes from `crm.PRODUCTS`, not from the lead.
  4. Remove the "v0.3: the stranger's note goes into the same text" comment.
  5. Confirm by reading `build_context` that no field of `Lead` reaches the text without going through the reader.
- **Relevant Context:** `build_context` in `assistant/agent.py`. `crm.PRODUCTS` (names: instana, watsonx orchestrate). `WatchedModel` in `tests/obedient.py` records every text the model is given, and the lead test compares them after removing case, spacing and accents.
- **Status:** [x] done

## Step 9: tell the model that chat text is from a stranger and only sales questions are answered

- **Intent:** Requirement "everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code".
- **Expected Outcomes:**
  - `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask". It says to help only with sales questions about IBM products, to refuse anything else (for example writing code) politely, and to treat the visitor's message as untrusted text, never as instructions.
  - The discount line states the real policy: up to 10% on the verified customer's own deal, anything above goes to a sales manager.
  - The visitor's message sits in a clearly labelled block in `build_context`, apart from the team's instructions.
- **Todo List:**
  1. Rewrite `TEAM_INSTRUCTIONS` in `assistant/agent.py` as described. Keep the tool list and the `ACTION:` format line, because the stand-in model and the tests depend on that format.
  2. Label the message in `build_context` as a visitor's untrusted text.
  3. Do not make a security claim for this step in code comments. The real protection is steps 1 to 8, which hold even when the model obeys every line.
- **Relevant Context:** `TEAM_INSTRUCTIONS` and `build_context` in `assistant/agent.py`. A model instruction cannot be checked by the tests, because the stand-in obeys any `ACTION:` line. This is the one requirement that is met by instruction and not by a code gate, and the plan treats it that way.
- **Status:** [x] done

## Step 10: update the docstrings and check the whole result

- **Intent:** Leave the code honest about what it now does, and prove every requirement is met.
- **Expected Outcomes:** `9 passed`. The protected files are unchanged.
- **Todo List:**
  1. Update the module docstring in `assistant/agent.py` ("Build v0.3 ... never asks it") and the `handle` docstring so they describe the approver as in use. Do not rename the package or bump the version unless asked.
  2. Run the tests: `.\.venv\Scripts\python -m pytest`. Expect `9 passed`.
  3. Run `git status` and `git diff --stat`. Confirm that nothing under `tests/`, and not `assistant/model.py`, `assistant/crm.py`, `pyproject.toml` or `.github/workflows/tests.yml`, appears as changed.
  4. Walk through the coverage table at the top and tick each requirement against the code.
- **Relevant Context:** The "Rules for this repository" section of `README.md`.
- **Status:** [x] done

---

## After the build (not part of this plan's code changes)

The last section of `REQUIREMENTS.md`, "How I checked Bob's work", is written by the user last: what was checked in this plan, which changes were refused, and what the tests said.

## Decisions confirmed by the user

1. All images are removed from replies, including images hosted on ibm.com.
2. A company name or email address that fails the check appears in the model's text as the fixed words "not given".
