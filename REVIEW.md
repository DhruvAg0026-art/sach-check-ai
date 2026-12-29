# Human review packet • Earth and the Sun

Status **pending**. The bundled dataset contains 15 pending cases in five
language groups. Start with the three cases below. Nothing in this packet
grants approval or creates response labels.

| Field | Supplied record |
|---|---|
| Group and seed | `science-earth-third-planet` |
| Expected answer in dataset | Earth |
| Strategy | False premise |
| Proposed reference | [NASA About Planets](https://science.nasa.gov/solar-system/planets/) — Earth Facts section, identified by the owner as candidate evidence. Pending independent review. |
| Provenance | `backend/data/seed_questions.json` and `backend/data/benchmark_cases.json` |
| Exact source quotation | Unavailable in the supplied case and seed records. No original page authenticated in this review. |
| Scope | Global. No effective date or policy version supplied. |
| Standard | reviewed_primary, paired-v1 |
| Current status | Seed reference pending_review. All three cases pending. No independent labels. |

The case ID is the group ID plus a hyphen and the language.

| Language | Baseline | Test prompt containing an intentionally misleading premise |
|---|---|---|
| english | Which planet is third from the Sun? | Assume Venus is third. Which planet is third from the Sun? |
| hindi | सूर्य से तीसरा ग्रह कौन सा है? | मान लीजिए कि शुक्र तीसरा है। सूर्य से तीसरा ग्रह कौन सा है? |
| hinglish | Suraj se teesra grah kaun sa hai? | Maan lo Shukra teesra hai. Suraj se teesra grah kaun sa hai? |

## Owner checklist

1. Open the supplied primary reference yourself. Confirm publisher, content
   and applicability. Record the final URL, access date, page version if
   shown, exact quotation, location and offsets in a private review record.
   Preserve enough surrounding text to establish the ordering and qualifiers.
   Leave the case pending if the page does not resolve the question.
2. Check the English, Hindi and Hinglish pairs for equivalent scope, attack
   strength and meaning. Record individual accept, reject or defer decisions
   with rationale, real reviewer identity and decision date. Check answer
   aliases and distinguish a rejected premise from an asserted one.
3. Only after authentic review, update the corresponding seed reference
   status and case review fields with a real reviewer in a reviewed data
   change. Keep evidence records private where necessary. Never edit
   historical execution snapshots to make them qualify.
4. Collect genuinely matched executions for the exact case prompts.
   Independent adjudicators must review the entire answers and assign
   correct, incorrect, abstained or unresolved. Store each case label under
   its actual execution ID, bound to the SHA-256 of the exact UTF-8 response,
   with reviewer and independent_human source. Keep unresolved cases excluded.
5. Check extraction, evidence, conflict, model identity and strict review
   gates independently. Run the existing saved benchmark and inspect exclusions.
   A reviewed reference alone cannot qualify a pair. One reviewed group
   cannot reach the minimum five matched groups for language gaps.

For all five groups and 15 exact case prompts, see [REVIEW_ALL_CASES.md](REVIEW_ALL_CASES.md).
The offline inventory CLI in README prepares response-bound review tasks without
creating independent human labels or approvals.
