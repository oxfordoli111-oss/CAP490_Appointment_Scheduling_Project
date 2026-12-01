# Does the Network Need One Booking System?

**Short answer:** Yes. The Network should run **one shared booking system with one shared database**, where every record carries a clinic ID and staff see only what their role and clinic allow. Clinics that currently run different systems should be connected through an **integration layer as a transition step**, not left separate permanently.

**Scope note:** This capstone does **not** propose building or replacing the booking system. Phase 1 already assumes the Network shares a central scheduling process and system. The project's machine learning module (no-show risk, clinic forecasts, staff plan) reads from that shared system. The prototype includes a small *demonstration* booking service with synthetic data, only so the data flow can be shown working end to end.

---

## 1. Plain-English terms

| Term | Meaning |
|---|---|
| Booking system | The software reception staff use to give a patient a time with a clinician |
| Slot | One bookable time, for example "Dr Rai, North Clinic, Tuesday 09:00–09:20" |
| Master patient index | One record per real person, so the same patient is not registered three times under three IDs |
| API | A defined way for one program to ask another for data or actions, for example "book slot 123 for patient 456" |
| Integration engine | Middleware that translates messages between different systems |
| HL7 FHIR | An international health-data standard. Its `Appointment`, `Slot` and `Patient` resources describe bookings in a common format (HL7 International, n.d.) |
| Transaction | A group of database steps that either all succeed or all fail. Two receptionists cannot both "win" the same slot |
| Read replica | A read-only copy of the database, so heavy reports and model training do not slow down booking |

---

## 2. The three options compared

**A** = a separate booking system in each clinic · **B** = one shared booking system for the network · **C** = clinics keep their own systems and exchange data through APIs or an integration engine

| Criterion | A. Separate systems | B. One shared system | C. Hybrid (integrated) |
|---|---|---|---|
| Appointment management | Each clinic manages only its own | One set of rules and one workflow everywhere | Each clinic's own rules; differences remain |
| Patient information consistency | Poor: same person stored differently in each clinic | **Strong:** one master patient index | Medium: depends on matching records across systems |
| Duplicate bookings | Cannot be detected across clinics | **Prevented** by one database rule and transactions | Detected *after* sync, so conflicts are possible during the delay |
| Appointment availability | Visible only per clinic | **Live, network-wide** | Near real time, only as fresh as the last sync |
| Cross-clinic scheduling | Phone calls between clinics | **Built in** | Possible, but each booking crosses system boundaries |
| Clinician and staff availability | A clinician working at two clinics can be double-booked | **One calendar per clinician** across clinics | Needs calendars merged across systems |
| Patient experience | Must contact each clinic separately | **One number or portal for every clinic** | One portal possible, but more failure points |
| Data sharing | Exports and spreadsheets | Native | Through interfaces that must be maintained |
| Machine learning integration | Data must be collected and cleaned from N formats | **One history table**; model trained on all clinics | Central copy needed; mapping errors likely |
| Reporting and analytics | Combined manually | **Network reports by default** | Possible from the central copy |
| Security and access control | N systems to secure and audit | **One place** for roles, logs and patches, but higher impact if breached | N systems plus interfaces (largest attack surface) |
| Maintenance | N upgrades, N vendors | **One** platform to maintain | N systems **plus** the integration layer |
| Implementation cost | Lowest now (already exists) | Highest up front (migration, training) unless the Network already has one | Medium: interface building per system |
| Scalability (new clinics) | New system per clinic | **Add a clinic record**; no new deployment | New interface per new system |

**Verdict:** B is best on 11 of 14 criteria. A wins only on cost today, and that saving is lost through manual work and missed capacity. C is the realistic **path** to B when clinics already have different software, but it is weaker as a permanent design.

---

## 3. Recommendation and justification

### Business justification (tied to the project's own requirements)

The project's goals, from Phases 1–3, need four things that only a shared system provides:

1. **Network-wide no-show model.** Phase 2 recommends one model trained on the Network's history. That needs one consistent history table, not N exports in different formats.
2. **Clinic-level demand forecast and staff plan.** Phase 3's plan moves clinicians and rooms by day. It needs to know every clinic's bookings and every clinician's calendar.
3. **Filling predicted gaps.** Phase 2's second action is offering likely-vacant slots to waiting patients. The waiting patient may be closer to another clinic, which needs cross-clinic availability.
4. **Fairness monitoring by group.** Comparing groups across the network needs one patient index; otherwise one patient counts as several.

### Technical design (summary)

- **One application** (web app plus HTTPS API) used by all clinics and the patient portal.
- **One PostgreSQL database.** Every table has `clinic_id`, and access rules limit staff to their clinic(s). Network managers can see all clinics.
- **Conflict prevention** in the database itself, not just the screen (Section 4, Q4).
- **The machine learning module reads from a read replica** and writes results back to a `predictions` table. Booking never waits for the model.
- **Transition:** a clinic that cannot move immediately connects through an integration engine using FHIR `Appointment`, `Slot` and `Patient` messages, and moves fully in a later wave.

![Booking architecture](diagrams/booking_architecture.png)

---

## 4. The ten questions answered

1. **Why would multiple clinics benefit from a shared platform?** One patient record, one clinician calendar, live availability everywhere, one source of data for the models, and one place to secure. It turns three small, separate queues into one network queue, so unused slots at one clinic can absorb overflow from another.

2. **What goes wrong with separate systems?** The same patient is registered several times; a clinician working at two sites can be double-booked; staff cannot see that another clinic has free slots; reports must be merged by hand; the model sees inconsistent data; and every system needs its own security patches and audits.

3. **How does a central system collect appointments from several clinics?** Clinics do not "send" bookings. They **create them directly** in the shared system through the same web screens and API, so every booking is stored once, with its `clinic_id`, at the moment it is made. Clinics still on a legacy system feed bookings through the integration engine (FHIR messages) until they move over.

4. **How are duplicate bookings prevented?** Three layers:
   - *Slot level:* each slot row has a status. Booking runs as **one transaction** that marks the slot as booked only if it is still free. The database's uniqueness rule (only one active appointment per slot) means a second, simultaneous attempt fails cleanly and the receptionist sees "slot just taken".
   - *Patient level:* a rule blocks the same patient from holding two **overlapping** appointments, or two appointments with the same clinician on the same day, unless a supervisor overrides it.
   - *Person level:* the master patient index matches new registrations on name, date of birth and phone (plus a national ID where lawful) and warns before creating a second record.

5. **How do administrators see availability across clinics?** A dashboard view groups free slots by date, clinic, specialty and clinician, from the same live database. Network managers see all clinics; clinic managers see their own by default.

6. **Can patients book at different clinics through one platform?** Yes. The phone line or portal searches all clinics, and the patient chooses by date or location. Their single record follows them.

7. **How do the models access history?** A scheduled job reads completed appointments (date, clinic, lead time, age band, earlier attendance, outcome) from the **read replica**, trains or scores, and writes risk scores and forecasts to the `predictions` table with a model version and timestamp. Identifiable fields such as name and phone are not given to the model.

8. **One shared database or separate clinic databases?** **One shared database**, separated by `clinic_id` plus access rules. Separate databases per clinic would bring back the cross-clinic problems in Q2 and make every network report a merge job. A separate *schema* per clinic was also rejected for the same reason. Large networks can later split the database by date ranges or region without changing the design.

9. **What happens if the central system goes down?**
   - The database runs with a **standby copy in another zone** that takes over automatically.
   - The application runs **two instances**, so one can fail without an outage.
   - **Nightly, each clinic receives a printable or exported schedule for the next two days.** During an outage, staff work from it and keep a paper booking log, which is entered after recovery.
   - **The model is not on the critical path.** If prediction fails, booking continues and the dashboard shows "scores unavailable". Detail is in `hosting_architecture.md`.

10. **Is it financially and technically realistic?** Yes, with one condition: **buy or configure, do not build from scratch.** Most multi-clinic networks already run a scheduling module inside their electronic record system. In that case, B costs mostly configuration and training, and this project's module connects to it. If clinics run different products, phase the change in through C, clinic by clinic. Writing a new production booking system in-house would be a separate, larger project and is **not recommended** here. It is listed as a Phase 5 option only if no suitable product exists. Hosting cost for the shared system plus the ML module at pilot scale is estimated at roughly US$150–450 a month (assumptions, see `hosting_architecture.md`).

---

## 5. Worked example: three clinics

The Network has **North**, **Central** and **East** clinics. Dr Rai works at North on Monday and Central on Wednesday.

| Situation | With separate systems (A) | With one shared system (B) |
|---|---|---|
| Mrs Gurung registers at North in May and at East in June | Two records with different IDs. Her no-show history is split, so her risk score is wrong | East's receptionist sees "possible match: Gurung, same date of birth and phone". One record, full history |
| Central's receptionist books Dr Rai for Monday 10:00 by mistake | Accepted. Dr Rai is double-booked; one patient is turned away on the day | Rejected: "Dr Rai is at North on Monday" |
| Thursday: North has a 40-patient waiting list; Central has 18 unbooked slots | Nobody notices | The dashboard shows Central's free slots. North's staff offer them to waiting patients |
| Nightly scoring | Three exports in three formats, cleaned by hand | One job scores all 3 clinics' next 14 days from one table |
| Friday forecast: East expects 12% more bookings | Not possible without combined data | The staff plan suggests moving one clinician-session from Central to East |
| The booking server fails at 10:00 | One clinic stops; the others don't know | The standby takes over within minutes. If it does not, every clinic works from last night's printed schedule and paper log |

---

## 6. How this changes the papers

- **Phase 1:** add a scope statement ("the Network uses, or will consolidate onto, one shared scheduling system; the project adds prediction to it; replacing that system is out of scope").
- **Phase 3:** add this architecture as a section with the diagram, and the database design (`Documentation/database_design.md`).
- **Phase 5:** recommend booking consolidation for any clinic still on a separate system, as **long-term** work (CLO 1).

## Reference

HL7 International. (n.d.). *Appointment* (FHIR R5). Retrieved December 1, 2026, from https://hl7.org/fhir/appointment.html
