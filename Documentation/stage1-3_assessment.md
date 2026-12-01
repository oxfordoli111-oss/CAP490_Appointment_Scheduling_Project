# CAP 490 Project Review: Stages 1–3 Assessment

**Project:** Improving Outpatient Appointment Scheduling Using Machine Learning-Based Demand and No-Show Prediction: An Implementation Plan for a Multi-Clinic Health Network
**Reviewed:** Week 2 Phase 1 paper, Week 3 annotated bibliography, Week 4 Phase 2 paper, Week 5 Phase 3 paper, risk register, working platform (`noshow_platform`), analysis package, and the CAP 490 syllabus.
**Status:** Assessment complete. Update, December 2026: the four decisions in Section 6 were taken (all as recommended) and every correction has been applied. See `correction_log.md` and `Academic_Documents/`.

---

## 1. First finding: the week labels in the review brief do not match the syllabus

The syllabus is the authority, so this review follows it. The brief describes Week 4 as "Project Planning", Week 5 as "Managing IT Projects and Risks" and Week 6 as "Project Design". The syllabus says otherwise:

| Week | What the review brief says | What the syllabus actually requires | What this means |
|---|---|---|---|
| 2 | Business justification | **Phase 1** – Background, Business Justification, Project Introduction (3–4 pages, ≥3 citations) | Matches |
| 3 | Research and technology evaluation | **Annotated bibliography** of 3–4 options (cover page, APA references) | The weighted matrix belongs to Week 4, not Week 3 |
| 4 | Project planning (WBS, schedule, budget) | **Phase 2** – Research and Recommendation, with decision criteria (3–5 pages) | WBS and schedule belong to **Phase 4 (Week 6)** |
| 5 | Managing IT projects and risks | **Discussion:** IT project risks. **Phase 3** – Project Design (5–7 pages) | Risk is the Week 5 *discussion*; the paper is the design |
| 6 | Project design | **Phase 4** – Implementation (2–3 pages) and **Phase 5** – Maintenance and Recommendations (1–2 pages) | **Not yet written** |

So the review does **not** add a "Week 4 project plan" chapter. The planning content the brief asks for (WBS, schedule, resources, training) is placed in Phase 4, which the syllabus requires in Week 6 and which still has to be written. The risk register and stakeholder sheet are class templates that do not appear in the syllabus; they still support CLO 2 and are reviewed below.

---

## 2. Syllabus compliance matrix

Key: ✅ met · ⚠️ partly met · ❌ missing

### 2.1 Assignment requirements

| Syllabus requirement | Evidence | Status | Gap or weakness |
|---|---|---|---|
| **W2 PA1:** information about the organization | Phase 1 "Organizational Background" | ✅ | The organization is a stated, representative "Network" (no real partner). Acceptable, and stated honestly |
| W2: current status and existing issues | "Current Status and Existing Issues" | ✅ | Current state is assumed, not measured; the paper says the baseline is the first project task |
| W2: business justification for executive approval | "Business Justification", "Request for Approval" | ✅ | No explicit, measurable **project objectives** and no **scope / out-of-scope** statement |
| W2: recommendation for work | "Recommended Technical Solution" | ⚠️ | Lists "carefully capped overbooking" as an action; Phase 2 later defers it and Phase 3 says overbooking is not used (contradiction) |
| W2: formal tone, 3–4 pages, ≥3 citations | About 4 body pages, 5 citations | ✅ | — |
| **W3 PA2:** research 3–4 options, with a summary of each | 4 options, 7 annotated sources | ✅ | **No source on demand forecasting**, which is half the project title |
| W3: APA 7 references, cover page | Present | ✅ | — |
| **W4 PA3:** summarize research and recommend | Phase 2 | ✅ | — |
| W4: describe the decision criteria | 5 weighted criteria and Table 1 | ⚠️ | Option 1 (reminders) is left out of the ranking. Scored honestly it would **win** (see Issue A2) |
| W4: readable by business and technical leaders, not overloaded with specs | Plain-language tables | ✅ | — |
| W4: at least 3–5 pages | About 8 body pages | ✅ | Above the minimum, which is allowed |
| **W5 PA4:** full solution details, mock-ups or functioning code | Platform screenshots, Listing 1, architecture figure | ✅ | — |
| W5: full description of functionality | "Platform Functionality and Screens" | ✅ | — |
| W5: diagrams (network, connectivity) | Figure 1 shows data flow only | ⚠️ | No **hosting / infrastructure** diagram and no **booking-system integration** design |
| W5: security tools and methods | "Security, Privacy, and Fairness" | ⚠️ | Sign-in, encryption and audit logs are listed as "future" with no named tools; no backup or recovery plan |
| W5: budget information | Table 4 ($56,063 pilot) | ⚠️ | One-time pilot only. No **yearly running cost**; the $200 a month hosting figure is not explained |
| W5: 5–7 pages | 7 body pages | ✅ | — |
| **W6 PA5:** Phase 4 schedule, tasks, timelines, training, component breakdown (e.g., Agile), code or framework examples, 2–3 pages | — | ❌ | **Not written yet** |
| W6: Phase 5 maintenance, support training, disaster recovery, updates, future recommendations, 1–2 pages | — | ❌ | **Not written yet** |
| W7 (later): executive summary, table of contents, lists of tables and figures, final conclusion | Combined Phase 1–3 file has none of these | — | Expected in Week 7, not now |
| All written work: APA 7 (cover, page numbers, headings, 1" margins, double spacing, hanging indents) | Cover, headings, spacing and indents present | ⚠️ | Cover still shows **[Student Name], [Instructor Name], [Due Date]** |

### 2.2 Course learning outcomes (every paper assignment maps to CLOs 1–4)

| CLO | Where the project shows it now | Status | What is missing |
|---|---|---|---|
| 1. Short-term vs long-term solutions | Not discussed anywhere | ❌ | Nowhere is "pilot with targeted reminders" (short term) separated from "network roll-out, booking consolidation, multi-year data" (long term). Easy to fix in Phases 2, 4 and 5 |
| 2. Risk management and risk identification process | Phase 2 risks, 12-row risk register | ⚠️ | Register lacks **system downtime**, **cyberattack or ransomware**, **cost or schedule overrun**, **cloud lock-in and data residency** |
| 3. Legal, regulatory and ethical protection of data | "Privacy rules of the Network's location apply" | ⚠️ | No law or framework is named. Fairness work is strong; legal grounding is weak |
| 4. Design, assess and modify a solution using the SDLC | Phases follow the SDLC in practice | ⚠️ | The term SDLC is never used and the phases are never mapped to it. Phase 4 should do this explicitly |

---

## 3. Week-by-week review

Each issue is labelled with the brief's six categories: **Academic**, **Technical**, **Factual**, **Calculation**, **Formatting**, or **Improvement** (not an error).

### Week 2 – Phase 1

| # | Issue | Type | Why it matters | Proposed correction |
|---|---|---|---|---|
| W2-1 | No measurable objectives | Academic | Leadership cannot approve what it cannot measure; Phase 3 metrics have nothing to trace back to | Add 4–5 SMART objectives, for example: "Within a 6-month pilot, reduce the no-show rate in pilot clinics by at least 2 percentage points against the first-month baseline, with no group's wait time rising more than the network average" |
| W2-2 | No scope or out-of-scope statement | Academic | Leaves the booking-system question open (see Section 5) | State in scope: prediction, forecasting, dashboard, pilot. Out of scope: replacing the clinical record system, automatic overbooking, clinical decisions |
| W2-3 | "Carefully capped overbooking" listed as an action | Academic (consistency) | Contradicts Phases 2 and 3 | Change to "possible later use of overbooking, only if pilot fairness results allow it" |
| W2-4 | "Demand forecast… by clinic" promised | Technical (consistency) | Phase 3 forecasts the whole network only | Keep the promise and deliver it: the data contain 81 facility locations (see W4-1) |
| W2-5 | Feasibility is thin | Improvement | The syllabus asks for a business case for executive approval | One paragraph covering data availability, skills, cost and an open-source stack |
| W2-6 | Every cited figure checked against the PDFs (Oikonomidi 23%, 43% and 13%, £750 million; Chong 19.3% to 15.9% and 17.2%; Huang 6–8%, 24–29% and ≥3%; Gurol-Urganci RR 1.14) | — | **All correct** | No change |

### Week 3 – Annotated bibliography

| # | Issue | Type | Why it matters | Proposed correction |
|---|---|---|---|---|
| W3-1 | No source on demand forecasting | Academic | The title promises demand prediction; no research supports the method chosen | Add a verified peer-reviewed source: **Luo, L., Luo, L., Zhang, X., & He, X. (2017). Hospital daily outpatient visits forecasting using a combinatorial model based on ARIMA and SES models. *BMC Health Services Research, 17*, Article 469. https://doi.org/10.1186/s12913-017-2407-9**. It used 301 training days at West China Hospital, found a strong weekly cycle, and a combined SARIMA + SES model gave test MAPE of 10.6–13.5% |
| W3-2 | Week 3 discussion named 4 criteria; Phase 2 uses 5 (adds "evidence of real-world benefit") | Improvement | A reader may see a change between weeks | One sentence in Phase 2 explaining why the fifth criterion was added |
| W3-3 | Annotations checked against full texts | — | Correct, and already corrected earlier from full PDFs | No change |

### Week 4 – Phase 2

| # | Issue | Type | Why it matters | Proposed correction |
|---|---|---|---|---|
| **W4-1** | Dataset described as having "neighborhood" (implying the patient's home area) and treated as a socioeconomic proxy | **Factual** | The dataset documentation describes `Neighbourhood` as **where the appointment takes place** (the facility location). This is a real, multi-site field: 81 locations, 39 of them with ≥1,000 appointments, median 38 appointments per location per day | Describe it correctly. It allows **clinic-level** forecasting and gives the prototype a genuine multi-site dimension. It still belongs in the fairness review, because a facility's catchment area reflects local income |
| **W4-2** | Option 1 (reminders) is excluded from the weighted ranking | **Academic / method** | Scoring Option 1 with 1 point for accuracy (it predicts nothing) gives 0.25×1 + 0.20×4 + 0.20×4 + 0.15×5 + 0.20×5 = **3.60**, higher than Option 3's 3.45. A reader who does this sum will see the recommendation as unsupported | Reframe honestly: Options 1 and 3 are **layers, not rivals**. Reminders are the *action*; the model decides *who* gets the more expensive action (a phone call). Score "reminders for all" and "reminders + model targeting" side by side, and make the pilot comparison the deciding evidence. This needs your approval (Decision 1) |
| W4-3 | Weighted sums for Options 2–4 | Calculation | Checked: 2.60, 3.45 and 3.40 | **Correct**, no change |
| W4-4 | "Predictive accuracy… and forecasts demand" in one criterion | Improvement | Options 2 and 4 do not forecast demand, so the criterion mixes two things | Define the criterion as no-show prediction accuracy and treat forecasting as a shared requirement |
| W4-5 | No short-term vs long-term framing | Academic (CLO 1) | Every paper assignment maps to CLO 1 | Add: short term = 6-month pilot with targeted reminders; long term = network roll-out, multi-year data, possible overbooking |

### Week 5 – Phase 3

| # | Issue | Type | Why it matters | Proposed correction |
|---|---|---|---|---|
| W5-1 | No booking-system design; data enter by manual CSV upload | Technical | A real network would not run on manual uploads. The design does not say where bookings live | Add the shared booking architecture (Section 5 and `booking_architecture.md`) |
| W5-2 | No hosting or infrastructure design; "a computer or server controlled by the organization" | Technical | The syllabus asks for diagrams and security tools | Add the hosting design (`hosting_architecture.md`) |
| W5-3 | No database design, user roles, functional or non-functional requirements, or test plan | Technical / Improvement | Needed to "make the solution work" | Add a short requirements table, an entity diagram and a roles table |
| W5-4 | Forecast is network-wide, not per clinic | Technical | Contradicts Phases 1 and 2 | Forecast per facility location (W4-1) |
| **W5-5** | The staff plan adds up predicted probabilities, but **calibration was never checked** | **Technical** | My check on the test period: average predicted risk 20.7%, actual no-show rate 18.3%. The plan therefore overstates expected no-shows by about 13% and **understates the clinicians needed**. Training covered weeks with a higher no-show rate (20.6%) than the test week (18.4%) | Measure calibration (Brier score, predicted vs actual by risk band), recalibrate on recent weeks, and show the check on the dashboard |
| W5-6 | "Neighbourhood" removed as a "socioeconomic" field | Factual | Same as W4-1 | Correct the wording. Keeping it out of the *no-show model* is still defensible for fairness; using it to *group forecasts by clinic* is not a fairness problem |
| W5-7 | Budget is one-time only; $200 a month hosting is unexplained | Academic | Leaders plan yearly budgets | Add a yearly running-cost table based on `hosting_architecture.md` |
| W5-8 | Security controls named only generally | Academic (CLO 3) | — | Name the tools (single sign-on, roles, TLS, encryption at rest, key vault, audit log, backups) and the frameworks (HIPAA Security Rule if US; Nepal's Individual Privacy Act 2018, which treats health data as sensitive, as the motivating setting). This depends on Decision 4 |
| W5-9 | Budget arithmetic: 18,000 + 12,000 + 7,500 + 4,000 + 4,800 + 2,450 = 48,750; 15% = 7,313; total 56,063. Staffing: 3,437 × 20 ÷ 60 ÷ 6 = 190.9 → 191; 3,437 ÷ 24 → 144; 1,076 × 5 ÷ 60 ÷ 4 → 23 | Calculation | — | **All correct** |
| W5-10 | Table 2 platform row and model rows use the same test week (1–8 June 2016, base rate 18.4%) | — | Checked | **Consistent**, no change |

### Risk register (supports CLO 2)

Present: privacy breach, unfair outcomes, poor data, unrepresentative data, prediction errors, model drift, staff resistance, over-reliance, integration failure, no benefit over reminders, one opportunity, unknown risks.

**Add:** (13) booking or dashboard outage during clinic hours; (14) ransomware or cyberattack; (15) cost overrun (cloud or SMS); (16) schedule slip; (17) data stored outside the permitted country or region; (18) poorly calibrated predictions leading to wrong staffing (new, from W5-5).

---

## 4. Machine learning and dataset validation

### 4.1 Medical Appointment No Shows dataset (Hoppen, n.d.)

| Check | Finding |
|---|---|
| Size | 110,527 rows × 14 columns. After cleaning: 109,899 rows (617 duplicates, 5 negative lead times, 5 ages above 110, and 1 negative age removed) |
| Target | `No-show` = "Yes" means the patient **did not** attend (the name is easy to misread). Raw rate 20.19%; 20.1% after cleaning |
| Missing values | **None** (0 nulls). Problems are wrong values, not empty ones |
| Data quality | Impossible ages; bookings dated after the visit; `Handcap` takes values 0–4 (a count, not yes/no); **appointment times are all midnight** (no time-slot analysis is possible); `PatientId` stored as a float and truncated, so patient history is only partly reliable |
| Class imbalance | 80/20. Accuracy is misleading (predicting "everyone attends" gives 80%). Use PR-AUC, recall and precision at the contact capacity |
| Leakage | Patient history must use **only earlier, completed visits** (the current analysis does this). Same-day bookings have the booking time *after* the midnight visit date, which needs care. Nothing recorded after the visit may be used |
| Multi-site? | **Yes, partly.** 81 facility locations in one city (Vitória, Brazil), public system, 2016 |
| Time span | **27 appointment days** (29 April to 8 June 2016) |

**What the dataset can and cannot prove.** It can show that the pipeline, models and dashboard work end to end on real-world appointment records from many sites. It **cannot** show that the model works for the Network: one city, one public system, one season, 2016 behaviour. The papers already say this; Phase 4 should repeat it as a go-live condition (local validation on the Network's own data).

### 4.2 No-show prediction: algorithms and metrics

| Model | Role | Result on test week (26,368 rows) |
|---|---|---|
| Logistic regression | **Baseline**, explainable, platform default | AUC 0.73 (0.72 without scholarship and facility) |
| Decision tree | Easy to show leaders | AUC 0.72 |
| Random forest | Comparison | AUC 0.73 |
| Gradient boosting (scikit-learn `HistGradientBoosting`; XGBoost is the same family of method) | Strongest candidate | AUC 0.73 (95% CI 0.726–0.742) |
| Rule: "longest wait first" | Non-ML benchmark | AUC 0.69 |

**Recommendation (unchanged, now justified):** logistic regression as the operational model, gradient boosting as the challenger, and the rule as the floor that any model must beat. XGBoost can be added as an optional challenger, but it should not be presented as necessary: the gain over logistic regression is about 0.01 AUC.

**Metrics to report** (some are new):
- ROC-AUC, plus **PR-AUC**. Logistic regression scored 0.32 and boosting 0.34, against 0.18 for random guessing.
- Precision, recall and **F1 at the operating point**, which is the top 25% of bookings (staff capacity).
- **Confusion matrix** at that point.
- **Calibration** (Brier score; predicted vs actual by risk band). This is new and required, because the staff plan adds probabilities together (W5-5).

**Fairness** (already partly done; should be standardised): for gender, age band, scholarship and facility location, report the flag rate, recall (the share of each group's no-shows that are caught) and precision. Use the gap between groups as the warning sign. A group-recall gap matters more than a flag-rate gap, because a group whose no-shows are missed gets less help.

### 4.3 Demand forecasting: methods and data sufficiency

**A concept error to fix in all papers:** booked appointments are not demand. Bookings are capped by available slots, so the series shows *booked volume*. True demand also includes requests that were turned away or wait-listed. The papers should say "booked appointment volume" and note that true demand needs request and waiting-list data, which the Network would add.

| Method | Fits 27 days of data? | Use |
|---|---|---|
| Seasonal naive (same weekday last week) | ✅ | Benchmark |
| Same-weekday moving average (last 4 weeks) | ✅ | **Current platform method**; MAPE about 4.9% against 5.6% for a flat average (network level) |
| Simple / Holt exponential smoothing per weekday (as in Luo et al., 2017) | ✅ | Add as a challenger; easy to build |
| Holt-Winters with a weekly cycle | ⚠️ | About 5 weekly cycles; possible but unstable |
| SARIMA | ❌ | Needs many seasonal cycles. Luo et al. trained on 301 days. Fitting it to 27 days would be overfitting. **Document it as the method for the Network's multi-year data**, not as something this dataset validates |

**Metrics:** MAE and RMSE always. MAPE only at network level, because per-clinic daily counts are small and MAPE becomes unstable. Use **WAPE** (total absolute error ÷ total actual) per clinic.

**Data the Network would need to add:** at least 2 years of daily bookings per clinic, specialty, clinician and slot length; appointment **times**; cancellations and reschedules with timestamps; waiting-list and turned-away requests; holidays and clinic closures; and reminder logs (sent, delivered, replied).

---

## 5. Special investigation summaries

Full write-ups: `System_Architecture/booking_architecture.md` and `System_Architecture/hosting_architecture.md`.

- **Booking:** recommend **one shared booking system with one shared database** in which every row carries a clinic ID. If clinics today run different systems, use **integration (HL7 FHIR) as the transition path**. Separate systems are rejected. Phase 1 already *assumes* a shared scheduling system, so this confirms the assumption rather than changing direction. **Building the booking system is not proposed as part of this capstone's scope:** the prediction module sits on top of it.
- **Hosting:** recommend **managed cloud (PaaS)** in one region with a database standby in a second zone, a nightly batch for predictions plus an instant single score at booking time, and monthly retraining with human sign-off. Hybrid hosting is the alternative if law requires identifiable data to stay in-country. The pilot is estimated at roughly **US$150–450 a month** (assumptions, not quotes), which is consistent with Phase 3's $200 a month line.

---

## 6. Decisions needed before Stage 4

1. **Phase 2 recommendation framing** (W4-2): reframe as "reminders + model targeting" with Option 1 scored, or keep the current table and strengthen the justification for leaving Option 1 out.
2. **Booking system scope:** keep the capstone as a prediction module on top of a shared booking system (the prototype includes a small *demonstration* booking service with synthetic data), or expand the scope to building the booking system.
3. **Build and test approach:** package installs are blocked in this workspace (FastAPI, Streamlit, XGBoost, statsmodels and Plotly are not installed). Choose how to verify.
4. **Jurisdiction** for privacy law and data residency: keep it neutral (US HIPAA as the example), write it for Nepal, or name a different one.
