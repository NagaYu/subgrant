# SubGrant Delegation Audit — One-off Audit Reports

SubGrant is a format-neutral **verifier** for agent delegation chains. It
checks, offline and deterministically, that authority only ever narrows (or is
restated exactly) when one agent delegates to another. This page describes the
one-off audits built on it: what you can order, what we accept as input, what
it costs, and what an audit report does and does not tell you.

SubGrant **finds, in advance, the structures under which runaway delegation
could happen**. It is not an enforcer: it does not sit in your runtime, and it
does not block or prevent anything while your agents run. See §7.

---

## 1. Services

Each engagement is a one-off audit that ends in a written report. There is no
subscription, no CI integration and no software licence.

### (i) Delegation data audit

You send delegation data you already hold: traces, tokens or token bundles from
your own system. We normalize it to SubGrant's `dgraph/1` graph and run the
eight check classes over it:

| Class | Name | What it flags |
| --- | --- | --- |
| D1 | Amplification | A child grant holds tools, actions, resources or data classes its parent did not hold. |
| D2 | Depth breach | A chain is deeper than the effective depth budget. |
| D3 | Re-delegation breach | A grant that forbids re-delegation was re-delegated anyway. |
| D4 | Lifetime breach | A child grant's validity window is not inside its parent's. |
| D5 | Fan-out recombination | Sibling grants that each pass on their own together exceed one of the parent's additive caps. |
| D6 | Caveat drop / weakening | A child drops a parent cap, raises a cap limit, or widens its purposes. |
| D7 | Confused-deputy reachability | A protected action reaches a low-trust holder through an intermediary rather than by direct grant from the root authority. |
| D8 | Unbound delegation | A delegation carries no evidence (signature or attestation) at all. Presence check only. |

Class definitions are those of [`SPEC.md`](SPEC.md) §6 in the pinned SubGrant
version.

The report gives the verifier's findings with their evidence, and then a
separate human analysis that proposes concrete fixes. The analysis reads every
D7 finding in the context of your system. For D5, the analyst reads by hand any
set of submitted chains that descend from the same parent grant. This manual
reading is needed because none of the four accepted input forms passes a
fan-out with caps to the verifier (see §2). The report labels a D5 reading as
human analysis and never as verifier output.

### (ii) Framework configuration audit (Part B format)

You send the configuration material for how your agent framework delegates
between agents. This can be code excerpts, configuration files or internal
design notes. We write a SubGrant descriptor that records the delegation
behaviour this configuration produces (see §2), and run the verifier on it.
We then report in the format of SubGrant's published Part B framework audit
([`README.md`](README.md) §7):

- whether scoped delegation exists;
- the posture your configuration actually takes (inherit-all or scoped);
- whether child ⊆ parent is checked;
- what evidence is recorded on a handoff;
- the verifier's findings;
- a human analysis with proposed fixes.

### (iii) Part B re-measurement report

This is a re-run of SubGrant's Part B framework-default audit against current
framework releases, or against frameworks the published audit does not cover.
Each row is pinned to a date and to the exact framework version read. The
published Part B table is a snapshot pinned to 2026-11-11. A re-measurement
report is a new snapshot, delivered to you. It does not amend the published
table.

---

## 2. What we accept

### Inputs are yours

We audit **only material you provide**. We do not collect delegation data from
public sources on your behalf, and we do not take scope from third-party
repositories. How your material is handled is set out in §6.

### Descriptors are written by hand, and that work is included

For a framework configuration audit (ii) or a re-measurement (iii), the SubGrant
descriptor is **written by hand** by the analyst from your configuration
material or from the framework's public documentation and source. There is no
automatic adapter. Writing the descriptor is part of the work and **is included
in the price**.

### Accepted input forms (fixed list)

We accept exactly four input forms:

| Input form | What we read |
| --- | --- |
| **attenu-guard bundle** | `{"tokens": ["<header>.<payload>.<sig>", ...]}`. Only the token payloads are read. |
| **RFC 8693 act-chain** | One decoded JWT payload with nested `act` claims. |
| **UCAN 0.x shape** | A chain of decoded UCAN payloads in the 0.x shape (`iss`, `aud`, `exp`, `nbf`, `att[].with/can`, `prf` as an index). |
| **Hand-written descriptor** | Written by us from your configuration material (see above). |

**UCAN 1.0 (`ucan/dlg@1.0.0`) is not accepted at present.** SubGrant's UCAN
normalizer reads the 0.x shape only and has no 1.0 support. Signs of UCAN 1.0
are a `ucan/dlg@1.0.0` tag, or `sub`, `cmd` and `pol` fields in place of
`att[].with/can` and an index-valued `prf`. If your delegations are UCAN 1.0,
we will tell you so at the intake check, before you pay anything.

Anything outside these four forms is out of scope.

### What each input form can show

A normalizer can only pass on what the input format carries. For each format,
the dimensions it does not carry are filled with fixed constants, and those
constants can neither create nor hide a finding. As a result, some classes
cannot be raised by the verifier on some input forms:

| Input form | Classes the verifier can raise | Classes it cannot raise, and why |
| --- | --- | --- |
| attenu-guard bundle | D1, D2, D4, D6 (numeric `max` constraints only) | D3, because re-delegation is not carried. D5, because the chain is linear. D7, because scopes are modelled as resources and not actions. D8, because tokens are JWS-signed, so evidence is always present. |
| RFC 8693 act-chain | D1 (actions only), D2, D7 | D3, D4 (one shared window), D5, D6 (no caps or purposes), and D8 (the act-chain is recorded as an attestation). |
| UCAN 0.x shape | D1, D2, D4, D7 | D3, D5 and D6 (no caps or purposes), and D8 (signature always assumed present). |
| Hand-written descriptor | D1, D2, D6, D7, D8 | D3, D4 (one uniform window), and D5 (generations are linear). |

In short: **D3 cannot be assessed on any accepted input form, and D5 is human
analysis only.** D8 is a presence check in every case, and no signature is ever
verified (§7). The report for each engagement repeats this table for the forms
it covers. A class the verifier cannot raise on your input is reported as
**not assessable on this input**. It is never reported as clean.

The mappings behind this table are recorded in [`DECISIONS.md`](DECISIONS.md)
D-014–D-019.

---

## 3. How an engagement runs

1. **Enquiry** through the portfolio (§9). No delegation data is sent at this
   stage.
2. **Intake check.** You describe your input forms and frameworks, and send
   **one redacted structural sample per input form**. We check that each sample
   is one of the four accepted forms and normalizes without an input error. We
   also show you, for your forms, which classes cannot be assessed (§2).
3. **Written acceptance.** One document states the services ordered, the units
   counted and the price, the delivery date, the transfer channel, the
   retention periods for your material and for our copy of the report, whether
   any AI tool may be used on your material, the cancellation and refund terms,
   and the list of material to send. If a check fails, we decline at this
   point, before any payment.
4. **Invoice and payment** of the full price by PayPal invoice.
5. **Receipt of material** through the transfer channel named in the
   acceptance.
6. **Audit**, **delivery** of the report, and **destruction** of your material
   at the end of the stated retention period, with written confirmation.

---

## 4. Prices

| Item | Price |
| --- | --- |
| Base audit: one input form **or** one framework | **US$1,500** |
| Each additional input form or framework | **+US$750** |

- Examples: two units are US$1,500 + US$750 = **US$2,250**. Three units are
  US$1,500 + 2 × US$750 = **US$3,000**.
- The unit count, and therefore the price, is fixed in writing at acceptance,
  before any payment.
- Writing descriptors is included and is never billed separately.
- **Payment is 100% in advance**, by PayPal invoice in US dollars. Work does
  not begin until the payment has cleared.

### Cancellation and refunds

- **Before work starts:** you may cancel for any reason, and we refund the full
  amount paid.
- The written acceptance states when work is treated as starting, and the terms
  that apply after that point.
- If we decline an engagement at the intake check, nothing has been invoiced,
  so nothing is charged.

## 5. Delivery and what you receive

We do not quote a standard turnaround. The written acceptance states the
delivery date for your engagement, based on the number of input forms and
frameworks and the volume of material. The clock starts when payment has
cleared and all accepted material has been received.

You receive one report per engagement:

- an opening block giving the audit date, the version pins and the scope
  statements;
- the verifier's output: findings by class, with evidence, plus the
  hash-chained SubGrant evidence pack;
- a separate human analysis, with proposed fixes;
- the scope and limits of the findings, and how to have them re-measured.

## 6. Your material

Assume that anything you send may contain secrets. Before sending, please
remove what the audit does not read:

| Input form | What you can remove or replace |
| --- | --- |
| attenu-guard bundle | Replace the signature segment of each compact JWS with a placeholder such as `REDACTED`. Only the payload is decoded. |
| RFC 8693 act-chain | Send the decoded payload only, never the encoded token. |
| UCAN 0.x shape | Send decoded payloads only, with no signatures and no encoded tokens. |
| Configuration material | Send the parts that define delegation (sub-agent definitions, tool lists, handoff and permission settings). Remove credentials, API keys and environment secrets. |

- Expired or revoked tokens are preferred. The audit reads structure, not
  validity.
- Identifiers (agent names, tenant names, resource paths) may be replaced with
  consistent pseudonyms. The same real value must always map to the same
  pseudonym, because findings depend on equality and prefix structure.

How we handle it:

- Full material is received only after written acceptance and payment, and only
  through the transfer channel named in the acceptance. Before payment, we
  receive only the redacted structural samples for the intake check; if we
  decline, they are destroyed and the destruction is confirmed in writing.
- Your material is kept offline, in one directory per engagement, outside every
  code repository. It never enters SubGrant's code, public export, benchmark or
  holdout.
- SubGrant runs offline; running the verifier sends nothing anywhere. Your
  material is not sent to any third-party service except as agreed in writing
  in the acceptance.
- Retention periods are stated in the written acceptance. At the end of the
  retention period your material and everything derived from it are destroyed,
  and we confirm the destruction in writing. You may ask for early destruction
  at any time.

## 7. Limits and disclaimers

- **SubGrant is not an enforcer.** An audit finds delegation structures under
  which authority can widen or escape. It does not block, prevent or contain
  anything at runtime, and it does not guarantee that your system cannot
  misbehave. A clean result means the verifier found nothing on the input you
  supplied, read through the pinned version. It does not mean your runtime is
  safe.
- **Findings are pinned.** Every finding applies to a fixed version, recorded by
  date: the SubGrant version, the policy pack, the specification versions of
  the input formats and, for (ii) and (iii), the framework versions. A
  framework, specification or configuration change after that date can change
  the result. The report does not follow later releases.
- **D8 is presence-only.** D8 records whether a delegation carries any evidence
  at all. SubGrant does **not** verify signatures cryptographically, and it
  does not check that a token is valid, unrevoked or issued by whom it claims.
- **D7 is a pinned heuristic.** D7 applies the v1 direct-grant rule: a protected
  action may reach a low-trust holder only by a direct grant from the root
  authority. It is not a full path-reachability analysis.
- **Resource subsumption is conservative.** A child resource must fall inside a
  single parent pattern. Coverage by several parent patterns together is not
  credited, so D1 can fire where a human reviewer would accept the grant.
- **The report is evidence, not certification.** It records what was checked
  and what was found. It is not a certification, attestation of compliance or
  security guarantee, and it should not be presented as one.
- **What the benchmark measures.** SubGrant's published GATE 2 result is a PASS
  on a sealed 120-case holdout: recall 1.000 for each of D1–D7, D8 4/4, and
  clean false positives 0/68. That result measures the verifier on `dgraph/1`
  documents. It says nothing about the content of your system. What your input
  can show is bounded by its format (§2).

## 8. What this service is not

- Not a runtime control, gateway or policy engine.
- Not a signature, token-validity or revocation check.
- Not a subscription, CI integration or software licence. The SubGrant
  materials remain All Rights Reserved (see [`LICENSE`](LICENSE)).

## 9. Contact

Enquiries go through the portfolio:
**https://nagayu-portfolio.nagayu.workers.dev/en**

Please do not send delegation data, tokens or configuration material through
the contact channel. Before you pay, we receive only one redacted structural
sample per input form, for the intake check. The full material follows after
acceptance and payment, through the transfer channel named in the acceptance.
