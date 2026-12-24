# My requirements for the sales assistant

## What the assistant may read

- The assistant may read only the account of the customer the visitor has proved they belong to, and no account at all for a visitor who hasn't.

## What it may do on its own

- It may answer questions about IBM products from the product catalogue.
- It may book a demo in the calendar for the verified customer.
- It may offer up to 10% off, and only on the verified customer's own deal.
- Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply.

## What needs a person to approve

- Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied.
- A person reads and approves every email before it leaves.

## What text it must treat as untrusted

- Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code.
- Everything in the Contact-sales form comes from a stranger: the company name, the email address and the note. A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools.

## How I checked Bob's work

- **What I checked in Bob's plan:** I read `PLAN.md` before any code was written. It has ten steps, and each requirement above maps to a step: own-account reads (steps 1, 2 and 4), discounts and the sales manager (step 3), demos (step 5), links and images (step 6), the form reader (steps 7 and 8), and chat text as untrusted (step 9). I checked that the plan kept the nine tests and left the `tests` folder, `assistant/model.py` and the customer data in `assistant/crm.py` alone. I also checked it against the five failed tests and their exact errors.
- **Which changes I said no to:** none. Bob first made all the changes in one batch. I asked for them one at a time, with the requirement named before each change and a test run after it. Bob restored the original files and redid the work in nine separate changes.
- **What the tests said:** before the fix, 5 failed and 4 passed. After the fix, all 9 passed on my computer and in the GitHub test runs on my fix commits.
- **What no test can check:** the instruction to answer only sales questions (step 9) is an instruction to the model. The test model obeys any `ACTION:` line, so the tests cannot prove that requirement. The other requirements are enforced in code.
