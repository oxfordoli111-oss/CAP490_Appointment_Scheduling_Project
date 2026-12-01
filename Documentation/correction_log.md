# Correction Log

Status key: **Applied** = changed in the corrected documents (December 2026) · **No change** = checked and correct · **Student action** = needs your input

Decisions taken by the student: (1) reframe Phase 2 as reminders for all plus model targeting; (2) keep the project as a module on a shared booking system; (3) build the full stack and split testing; (4) jurisdiction-neutral, with the HIPAA Security Rule as the example standard.

Types: Academic · Technical · Factual · Calculation · Formatting · Improvement (not an error)

| ID | Document | Original issue | Recommended correction | Reason | Type | Status |
|---|---|---|---|---|---|---|
| W2-1 | Phase 1 | No measurable objectives | Add 4–5 SMART objectives | Leaders approve measurable goals; later metrics need something to trace back to | Academic | Applied |
| W2-2 | Phase 1 | No scope or out-of-scope statement | Add one. Replacing the booking/record system is out of scope | Settles the booking-system question | Academic | Applied |
| W2-3 | Phase 1 | "Carefully capped overbooking" listed as an action | "Possible later use, only if pilot fairness results allow it" | Contradicts Phases 2 and 3 | Academic | Applied |
| W2-4 | Phase 1 | Forecast "by clinic" promised but not delivered | Deliver a per-facility forecast | Consistency | Technical | Applied |
| W2-5 | Phase 1 | Thin feasibility | One feasibility paragraph | Supports the approval request | Improvement | Applied |
| W2-6 | Phase 1 | All cited figures | Checked against PDFs | Correct | — | No change |
| W3-1 | Annotated bibliography | No demand-forecasting source | Add Luo et al. (2017), *BMC Health Services Research, 17*, 469 (verified) | Half the title has no research support | Academic | Applied |
| W3-2 | Bibliography / Phase 2 | 4 criteria in Week 3, 5 in Week 4 | Explain why "evidence of real-world benefit" was added | Consistency across weeks | Improvement | Applied |
| W4-1 | Phase 2 | `Neighbourhood` treated as patient area / socioeconomic proxy | Describe it as the facility location (81 sites); use it for per-clinic forecasting; keep it in the fairness review | The dataset documentation defines it as where the appointment takes place | Factual | Applied |
| W4-2 | Phase 2 | Option 1 left out of the ranking; scored honestly it gets 3.60, above Option 3's 3.45 | Reframe as "reminders + model targeting" and score Option 1 | Otherwise the recommendation looks unsupported | Academic | Applied |
| W4-3 | Phase 2 | Weighted sums 2.60 / 3.45 / 3.40 | Re-calculated | Correct | Calculation | No change |
| W4-4 | Phase 2 | Accuracy criterion mixes prediction and forecasting | Split the definition | Clarity | Improvement | Applied |
| W4-5 | Phase 2 | No short-term vs long-term framing | Add it | CLO 1 | Academic | Applied |
| W5-1 | Phase 3 | No booking-system design; manual CSV upload | Add the shared booking architecture | The design must say where bookings live | Technical | Applied |
| W5-2 | Phase 3 | No hosting design | Add the managed-cloud design and diagram | The syllabus asks for diagrams and tools | Technical | Applied |
| W5-3 | Phase 3 | No database design, roles, requirements or test plan | Add them | Completeness | Technical | Applied |
| W5-4 | Phase 3 | Network-only forecast | Per-facility forecast | Consistency with Phases 1–2 | Technical | Applied |
| W5-5 | Phase 3 / platform | Staff plan sums probabilities; calibration never checked (20.7% predicted vs 18.3% actual) | Measure and recalibrate; show calibration on the dashboard | Plan overstates no-shows by about 13% and understates clinicians | Technical | Applied |
| W5-6 | Phase 3 | "Neighbourhood" called socioeconomic | Correct the wording | Same as W4-1 | Factual | Applied |
| W5-7 | Phase 3 | One-time budget only; $200 a month unexplained | Add a yearly running-cost table and a hosting range | Planning | Academic | Applied |
| W5-8 | Phase 3 | Security tools and laws not named | Name the controls and the frameworks | CLO 3 | Academic | Applied |
| W5-9 | Phase 3 | Budget and staffing arithmetic | Re-calculated | Correct | Calculation | No change |
| W5-10 | Phase 3 | Table 2 test-week consistency | Checked | Consistent | — | No change |
| R-1 | Risk register | Missing outage, cyberattack, cost overrun, schedule slip, data residency, calibration risks | Add 6 rows | CLO 2 | Academic | Applied |
| ALL-1 | All papers | "Demand" used for booked volume | Say "booked appointment volume"; true demand needs waiting-list data | Concept accuracy | Technical | Applied |
| ALL-2 | All papers | SDLC never named | Map phases to the SDLC in Phase 4 | CLO 4 | Academic | Applied |
| ALL-3 | Cover pages | [Student Name], [Instructor Name], [Due Date] | Student to fill in | APA cover page | Formatting | Student action |
| W6 | Phases 4–5 | Not written | Write per the syllabus (schedule, Agile components, training, code; maintenance, DR, updates, future work) | Required in Week 6 | — | Applied |

## Additional corrections made during the build

| ID | Document | Issue found | Correction | Type | Status |
|---|---|---|---|---|---|
| B-1 | Model | SMS-sent field used as a model input, although it is the action the model helps decide (feedback loop) | Removed; AUC changed only 0.720 → 0.719 | Technical | Applied |
| B-2 | Phase 3 | Fairness: model rarely flags patients aged 65+ (recall 5.8% vs 68% for ages 18–39) | Reported openly; pilot reserves part of contact capacity for older patients | Technical / ethical | Applied |
| B-3 | Phase 3 | Per-clinic forecast error (WAPE 16%) far larger than network error (MAPE ~5%) | Stated; staff plans reviewed by managers, not applied automatically | Technical | Applied |
| B-4 | Phase 3 budget | Hosting line replaced with a range-based figure; yearly running cost added ($47,380) | Total one-time budget now about $56,753 (was $56,063) | Calculation | Applied |
| B-5 | Phase 3 | Rooms per day assumption changed from 24 to 21 visits per room (matches 21 twenty-minute slots per day) | Updated | Improvement | Applied |
| B-6 | Phase 3 budget, Phase 5 | Budget restated in Nepalese rupees (NPR) at Nepali rates; only cloud hosting billed in USD, converted at the NRB selling rate of NPR 147.99 (1 Dec 2026) plus 13% VAT | One-time budget about NPR 1,008,564 (≈ USD 6,815); yearly running cost about NPR 1,359,729 (≈ USD 9,188) | Improvement (local context) | Applied |
| B-7 | Phase 3 | Test sentence updated after the student ran the suite on a Windows laptop | "All 56 automated tests pass … including six end-to-end API tests" | Factual update | Applied |
