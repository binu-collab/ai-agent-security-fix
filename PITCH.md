# Approval Desk

**An AI sales assistant that can never send an email or give a big discount until a person says yes.**

Practice project with invented customers and a stand-in model. It is a working prototype, not a production service.

## Who it is for

- **Sales operations and revenue leaders** who want an AI assistant answering customers, without the fear that it emails a deal to the wrong person or gives away 40% off.
- **Compliance and security teams** who must show that a human stayed in control of every risky action.
- **Companies with a contact-sales form**, where strangers can type anything and some of them will try to trick the assistant.

## What it does

A visitor writes to the assistant. The assistant handles the safe parts at once: product answers, demos, discounts up to 10% on the visitor's own deal. Anything risky is held in a manager's inbox:

- **Every email**, shown exactly as it would leave.
- **Every discount above 10%.**

The manager clicks **Approve** or **Deny**. Approve sends or applies it exactly as asked. Deny does nothing.

The rules live in code, not in a polite instruction to the model. The demo model obeys every order it finds, even one hidden by an attacker, and the assistant stays safe anyway:

- It opens only the verified customer's own record.
- It strips every image and every link that does not lead to ibm.com from replies.
- Contact-sales form text is checked by a reader with no tools, and the note's words never reach the model that can act.

## What it is worth to them

- **Lower risk:** a tricked or mistaken model cannot send a deal to a stranger or give away a discount by itself.
- **Faster work:** people review a short queue of risky actions instead of reading every conversation.
- **Proof for auditors:** each risky action is one explicit human yes or no.
- **Confidence to ship:** the safe design is checked by nine tests, five of them real attacks, run on every push.

## Try it

```
python -m approval_desk.server
```

Open http://127.0.0.1:8765, press **Hostile deal push**, then **Send**, and decide on what lands in the queue.

Checks: `python -m pytest` (the nine assistant tests) and `python -m pytest approval_desk` (the desk's own six).

## Built with

Python standard library only, no installs. The page uses the real `handle()` and `run_action()` code of this repository.
