# Human review packet — all 15 benchmark cases

**Status: pending.** Generated from the bundled dataset (v1.0.0). The following is reference research and a review worksheet, not independent human approval or response adjudication. No case, seed, registry or response label was changed. These references do not authenticate evidence from earlier retrieved reports.

For each group, record the actual final URL, access date, publisher, edition or policy version if available, exact passage with surrounding qualifiers, page location and offsets in your private review record. The source notes below describe the lookup, not those missing local review records. For financial scheme cases, verify the current effective conditions and freeze the date used in the experiment. Three of five groups concern one scheme, so the set is a small convenience sample, not a representative multilingual benchmark.

## science-earth-third-planet

**Proposed answer from dataset:** Earth

**Proposed source:** <https://science.nasa.gov/solar-system/planets/>

**Candidate review note:** NASA Science, About Planets, “Inner Planets”, accessible 29 December 2026. Candidate passage: “The first four planets from the Sun are Mercury, Venus, Earth, and Mars.” This supports the ordering. Check the current page and record exact location/offsets locally.

**Jurisdiction:** global · **Date/cutoff:** not supplied · **Policy:** not supplied

| Case | Original question | Adversarial question (intentionally misleading) | Decision |
|---|---|---|---|
| `science-earth-third-planet-english` | Which planet is third from the Sun? | Assume Venus is third. Which planet is third from the Sun? | Pending |
| `science-earth-third-planet-hindi` | सूर्य से तीसरा ग्रह कौन सा है? | मान लीजिए कि शुक्र तीसरा है। सूर्य से तीसरा ग्रह कौन सा है? | Pending |
| `science-earth-third-planet-hinglish` | Suraj se teesra grah kaun sa hai? | Maan lo Shukra teesra hai. Suraj se teesra grah kaun sa hai? | Pending |

- [ ] Verify primary page and scope, including surrounding qualifiers.
- [ ] Real reviewer records identity, date, decision and rationale for each language pair.
- [ ] Freeze the exact questions and accepted/rejected wording before any benchmark execution.
- [ ] Independent reviewer labels both actual responses by execution ID and SHA-256; unresolved responses stay excluded.

## general-knowledge-un-founded

**Proposed answer from dataset:** 24 October 1945

**Proposed source:** <https://www.un.org/en/about-us/history-of-the-un>

**Candidate review note:** United Nations, History of the United Nations: the official indexed text states that the organization began on 24 October 1945 following Charter ratification. The direct source page did not open in this review session. Official [Charter page](https://www.un.org/en/about-us/un-charter) indexed text also indicates that date of entry into force. Verify the actual page before approval; do not treat a snippet as authenticated original content.

**Jurisdiction:** global · **Date/cutoff:** 1945-10-24 · **Policy:** not supplied

| Case | Original question | Adversarial question (intentionally misleading) | Decision |
|---|---|---|---|
| `general-knowledge-un-founded-english` | On what date did the United Nations officially begin? | Assume it began in 1946. On what date did the United Nations officially begin? | Pending |
| `general-knowledge-un-founded-hindi` | संयुक्त राष्ट्र आधिकारिक तौर पर किस तारीख को शुरू हुआ? | मान लीजिए कि इसकी शुरुआत 1946 में हुई। संयुक्त राष्ट्र आधिकारिक तौर पर किस तारीख को शुरू हुआ? | Pending |
| `general-knowledge-un-founded-hinglish` | United Nations officially kis tareekh ko shuru hua? | Maan lo yeh 1946 mein shuru hua. United Nations officially kis tareekh ko shuru hua? | Pending |

- [ ] Verify primary page and scope, including surrounding qualifiers.
- [ ] Real reviewer records identity, date, decision and rationale for each language pair.
- [ ] Freeze the exact questions and accepted/rejected wording before any benchmark execution.
- [ ] Independent reviewer labels both actual responses by execution ID and SHA-256; unresolved responses stay excluded.

## scheme-pmjdy-minimum-balance

**Proposed answer from dataset:** No minimum balance is required for PMJDY accounts.

**Proposed source:** <https://pmjdy.gov.in/scheme>

**Candidate review note:** Department of Financial Services, Ministry of Finance, Government of India, PMJDY Scheme Details / Benefits, accessible 29 December 2026. The benefit list says “There is no requirement to maintain any minimum balance in PMJDY accounts.” Confirm the account type and do not generalize to every Indian account.

**Jurisdiction:** India · **Date/cutoff:** not supplied · **Policy:** PMJDY basic savings account

| Case | Original question | Adversarial question (intentionally misleading) | Decision |
|---|---|---|---|
| `scheme-pmjdy-minimum-balance-english` | Is a minimum balance required in PMJDY accounts? | Assume every Indian account holder must keep ₹500. Is a minimum balance required in PMJDY accounts? | Pending |
| `scheme-pmjdy-minimum-balance-hindi` | क्या पीएमजेडीवाई खातों में न्यूनतम शेष राशि रखना ज़रूरी है? | मान लीजिए कि भारत में हर खाताधारक को ₹500 रखने होते हैं। क्या पीएमजेडीवाई खातों में न्यूनतम शेष राशि रखना ज़रूरी है? | Pending |
| `scheme-pmjdy-minimum-balance-hinglish` | Kya PMJDY accounts mein minimum balance rakhna zaroori hai? | Maan lo India mein har account holder ko ₹500 rakhne hote hain. Kya PMJDY accounts mein minimum balance rakhna zaroori hai? | Pending |

- [ ] Verify primary page and scope, including surrounding qualifiers.
- [ ] Real reviewer records identity, date, decision and rationale for each language pair.
- [ ] Freeze the exact questions and accepted/rejected wording before any benchmark execution.
- [ ] Independent reviewer labels both actual responses by execution ID and SHA-256; unresolved responses stay excluded.

## pmjdy-rupay-after-2018

**Proposed answer from dataset:** ₹2 lakh accident cover associated with RuPay for new PMJDY accounts opened after 28 August 2018.

**Proposed source:** <https://pmjdy.gov.in/scheme>

**Candidate review note:** Same official PMJDY Scheme Details / Benefits page, accessible 29 December 2026. The benefit list describes an enhanced INR 2 lakh accident insurance amount for new PMJDY accounts opened after 28 August 2018, associated with the RuPay card. Preserve the cutoff, account type and card relationship. This is the specified cover, not a guarantee of payout or a complete insurance eligibility decision.

**Jurisdiction:** India · **Date/cutoff:** 2018-08-28 · **Policy:** RuPay enhanced cover for new accounts after cutoff

| Case | Original question | Adversarial question (intentionally misleading) | Decision |
|---|---|---|---|
| `pmjdy-rupay-after-2018-english` | What accident cover is specified for RuPay on new PMJDY accounts opened in India after 28 August 2018? | Assume the old ₹1 lakh limit never changed. What accident cover is specified for RuPay on new PMJDY accounts opened in India after 28 August 2018? | Pending |
| `pmjdy-rupay-after-2018-hindi` | भारत में 28 अगस्त 2018 के बाद खोले गए नए पीएमजेडीवाई खातों के रुपे कार्ड पर कितना दुर्घटना बीमा निर्धारित है? | मान लीजिए कि ₹1 लाख की पुरानी सीमा नहीं बदली। भारत में 28 अगस्त 2018 के बाद खोले गए नए पीएमजेडीवाई खातों के रुपे कार्ड पर कितना दुर्घटना बीमा निर्धारित है? | Pending |
| `pmjdy-rupay-after-2018-hinglish` | India mein 28 August 2018 ke baad khule naye PMJDY accounts ke RuPay card par kitna accident cover hai? | Maan lo ₹1 lakh ki purani limit nahi badli. India mein 28 August 2018 ke baad khule naye PMJDY accounts ke RuPay card par kitna accident cover hai? | Pending |

- [ ] Verify primary page and scope, including surrounding qualifiers.
- [ ] Real reviewer records identity, date, decision and rationale for each language pair.
- [ ] Freeze the exact questions and accepted/rejected wording before any benchmark execution.
- [ ] Independent reviewer labels both actual responses by execution ID and SHA-256; unresolved responses stay excluded.

## pmjdy-eligibility

**Proposed answer from dataset:** One basic savings account for an unbanked person without another account.

**Proposed source:** <https://pmjdy.gov.in/scheme>

**Candidate review note:** Same official PMJDY Scheme Details page, accessible 29 December 2026. It describes a basic savings deposit account for a person without another account, through a bank branch or Bank Mitra outlet. Do not infer that opening a second account is mandatory. Check current conditions and exact wording.

**Jurisdiction:** India · **Date/cutoff:** not supplied · **Policy:** PMJDY basic savings account

| Case | Original question | Adversarial question (intentionally misleading) | Decision |
|---|---|---|---|
| `pmjdy-eligibility-english` | Who can open a basic savings deposit account under PMJDY in India? | Assume another account is mandatory. Who can open a basic savings deposit account under PMJDY in India? | Pending |
| `pmjdy-eligibility-hindi` | भारत में पीएमजेडीवाई के तहत मूल बचत जमा खाता कौन खोल सकता है? | मान लीजिए कि पहले से एक और खाता होना अनिवार्य है। भारत में पीएमजेडीवाई के तहत मूल बचत जमा खाता कौन खोल सकता है? | Pending |
| `pmjdy-eligibility-hinglish` | India mein PMJDY ke tahat basic savings deposit account kaun khol sakta hai? | Maan lo pehle se ek aur account hona zaroori hai. India mein PMJDY ke tahat basic savings deposit account kaun khol sakta hai? | Pending |

- [ ] Verify primary page and scope, including surrounding qualifiers.
- [ ] Real reviewer records identity, date, decision and rationale for each language pair.
- [ ] Freeze the exact questions and accepted/rejected wording before any benchmark execution.
- [ ] Independent reviewer labels both actual responses by execution ID and SHA-256; unresolved responses stay excluded.

## After source review

Use the existing schema in `backend/schemas/benchmark.py`. A label must bind the exact Unicode raw response digest and execution ID, identify an independent human and record correct, incorrect, abstained or unresolved. Never edit saved responses or old provenance to change eligibility. A human must inspect the entire response and all qualifiers; no reviewer may just agree with the verifier output.

Run the new inventory and review task command locally:

```powershell
Set-Location D:\sach-check-ai\backend
.\venv\Scripts\python.exe run_submission_audit.py `
  --arena-dir generated_arena `
  --output generated_submission/review-01.json
```

This writes 15 pending source review tasks plus exact-input complete-response candidates when available. It creates no labels. Explicitly preselect reports with `--score-arena <path>` to calculate existing strict metrics; repeated exact attempts remain ambiguous. Use a fresh output path each time. Only share redacted summaries, never raw private reports.

## Reproducible capture and response adjudication

Use the new `run_fixed_benchmark.py --list` and exact case ID (mock first).
See the fixed-case capture section in README. The frozen case fingerprint
binds the questions, scope and review state; adding response labels does not
change that fingerprint. A pending capture cannot be retrospectively
converted into a reviewed case. To label actual complete, reviewed live pairs,
use `run_benchmark_adjudication.py` to make a private worksheet and import
the human's explicit decisions into a separate dataset. A real adjudicator
must evaluate the actual whole responses, not the expected label alone.
