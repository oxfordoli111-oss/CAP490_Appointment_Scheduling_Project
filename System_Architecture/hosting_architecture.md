# Hosting and Infrastructure: What the Project Actually Needs

## 1. What is wrong with the current hosting design

Phase 3 says only that the platform "runs on a computer or server controlled by the organization", and that sign-in, encryption and audit logs come later. That fits a laptop demonstration, but it is not a design leaders can approve: no availability plan, no backups, no named security controls, and an unexplained $200 a month line in the budget.

## 2. What the workload really is (sizing first)

| Component | Real load at pilot scale (3 clinics) | Real load at network scale (~20 clinics) |
|---|---|---|
| Booking web app and API | A few dozen staff users; a few thousand bookings a day | Hundreds of users; tens of thousands of bookings a day |
| Database | Under 1 GB a year of appointment rows | A few GB a year |
| No-show scoring | Logistic regression scores thousands of bookings in **under a second** on one CPU | Same; still trivial |
| Forecast | Seconds per night | Minutes per night |
| Retraining | Minutes, once a month | Under an hour, once a month |

**Conclusion:** this is a **small** system. No GPUs, no big-data cluster and no Kubernetes are justified. The real requirements are **availability during clinic hours, security, backups and auditability**, not computing power.

## 3. On-premises vs cloud vs hybrid

| Factor | On-premises | Cloud (managed services) | Hybrid |
|---|---|---|---|
| Up-front cost | Servers, storage, UPS, licences | None | Some |
| Running cost | Power, cooling, hardware refresh, staff | Monthly fee that scales with use | Both |
| Availability | Needs two servers, backup power and a second site for real resilience | Standby database in a second zone and automatic restarts are **built-in options** | Depends on the weakest part |
| Backups and disaster recovery | Must be built and tested by staff | Automatic daily backups and point-in-time restore; copy to a second region | Mixed |
| Security patching | Network IT staff | Provider patches the platform; Network secures the app and its data | Split |
| Data residency and control | **Full control**; data stay in-country | Depends on available regions | Identifiable data on-site, models in cloud |
| Skills needed | Server, storage and network administration | Cloud configuration | Both (highest) |
| Fit for this project | Overkill for a small workload, unless law requires it | **Best fit** | Only if law requires identifiable data to stay on-site |

### Recommendation: managed cloud (Platform-as-a-Service), with hybrid as the fallback

- **Why cloud:** the workload is small, availability and backups come built in, there is no hardware to buy for a pilot, and costs grow only as clinics are added.
- **Why managed (PaaS), not self-managed virtual machines:** the provider patches the operating system and database, which removes the work most likely to be skipped by a small IT team.
- **When to choose hybrid instead:** if the law of the Network's location requires identifiable health data to stay in-country, or no compliant cloud region exists. Then the booking database stays in the Network's own data centre, and only **de-identified** training data are sent to the cloud for model work. (For the Nepal setting that motivates the project: no major cloud provider had a data-centre region in Nepal at the time of writing, and the Individual Privacy Act 2018 treats health information as sensitive. A legal review would decide between cloud in a neighbouring region and hybrid.)
- **Which provider:** Microsoft Azure, AWS and Google Cloud all offer equivalent managed services (table below). Choose the one the Network already has an agreement with. For US health data, the provider must sign a HIPAA Business Associate Agreement; all three offer one for eligible services.

| Need | Microsoft Azure | AWS | Google Cloud |
|---|---|---|---|
| Web app and API containers | App Service / Container Apps | App Runner / ECS Fargate | Cloud Run |
| Managed PostgreSQL with standby | Azure Database for PostgreSQL – Flexible Server (zone-redundant HA) | RDS for PostgreSQL (Multi-AZ) | Cloud SQL for PostgreSQL (HA) |
| Scheduled ML job | Container Apps Jobs | ECS scheduled task / EventBridge | Cloud Run Jobs + Cloud Scheduler |
| File and model storage | Blob Storage | S3 | Cloud Storage |
| Secrets | Key Vault | Secrets Manager | Secret Manager |
| Single sign-on | Microsoft Entra ID | IAM Identity Center / Cognito | Cloud Identity |
| Monitoring and logs | Azure Monitor | CloudWatch | Cloud Monitoring and Logging |

## 4. Proposed architecture

![Hosting architecture](diagrams/hosting_architecture.png)

### Where each part runs

| Question | Answer |
|---|---|
| Booking application | Web front end served by the API container (two instances) |
| Admin dashboard | Separate container. It reads data **only through the API**, never directly from the database, so every view is permission-checked and logged |
| Backend API | FastAPI container, two instances behind the platform's load balancer |
| Appointment records | Managed PostgreSQL, primary plus standby in a second zone |
| Shared access across clinics | All clinics use the same API. Access rules filter rows by `clinic_id` and role |
| Backups | Automatic daily backups plus point-in-time restore (for example, 14–35 days), copied to a second region; a **restore test every quarter** |
| No-show model | (a) **Instant:** when a booking is created, the API scores it in memory, which takes milliseconds; (b) **nightly:** the batch job rescores all bookings for the next 14 days, because lead time and history change |
| Demand forecast | Nightly batch per clinic, for the next 14 days |
| Real time or scheduled? | Both, as above. Instant scoring gives receptionists a hint at booking time; the nightly batch builds the contact list and staff plan |
| Retraining | Monthly batch trains a candidate model, compares it with the current one on the latest weeks (accuracy, calibration, group fairness), and saves the report. **A named person approves** before it replaces the live model. Models are stored as versioned files, and every prediction records the model version |

### How the parts communicate

1. Browser → **HTTPS** → API. TLS is handled by the platform; sign-in through single sign-on returns a token.
2. API → database: SQL over TLS, using a database account with only the rights the API needs.
3. Dashboard → API: HTTPS with the user's token. The dashboard holds no database password.
4. ML job → **read replica** (reads history) → `predictions` table (writes scores, version, time).
5. API → SMS gateway: reminder text only ("You have an appointment at North Clinic on 3 June at 09:00. Reply 1 to confirm, 2 to cancel"). **No diagnosis or risk score is ever sent.**
6. All services → monitoring: errors, response times, logins, exports and model-job results.

### Security controls (named)

| Control | How |
|---|---|
| HTTPS | TLS 1.2 or higher only; HTTP redirected; HSTS header |
| Authentication | Single sign-on with multi-factor authentication for all staff |
| Authorisation (role-based access) | Roles: receptionist, clinician, clinic manager, network manager, data analyst, system administrator. Clinic-scoped by default. Analysts see de-identified data only |
| Encryption | At rest: managed-disk and database encryption (provider-managed keys, or customer-managed keys if policy requires). In transit: TLS everywhere |
| Secure API communication | Short-lived tokens, input validation, rate limiting, no secrets in code (key vault) |
| Audit logs | Who viewed, created, changed, exported or cancelled what, and when. Kept for the period policy requires; tamper-resistant storage |
| Database protection | Private network only (no public IP); least-privilege accounts; automatic patching |
| Backup and disaster recovery | Recovery point objective (RPO): **15 minutes or less** (point-in-time restore). Recovery time objective (RTO): **4 hours or less** for a full region loss; minutes for a single-zone failure |

### Performance and availability

| Question | Answer |
|---|---|
| Supporting more clinics | Add clinic rows; the same deployment serves all of them |
| Higher traffic | Add API instances (horizontal scaling); move the database up a size; add a read replica for reports |
| Server failure | The second API instance keeps serving; the database standby takes over automatically |
| Minimising downtime | Updates deployed one instance at a time; maintenance outside clinic hours; health checks restart failed containers |
| Monitoring | Alerts on error rate, response time above 2 seconds, failed logins, a nightly ML job that did not finish, backup failure, and a drop in model accuracy |
| Clinic fallback | Nightly two-day schedule export at every clinic; paper booking log; re-entry after recovery |

## 5. Indicative cost

**No provider list prices could be verified from this workspace.** The Azure and AWS pricing pages load their price tables with scripts, and the Azure retail-price service was not reachable. One third-party listing (Bytebase, not the provider) shows the smallest AWS RDS PostgreSQL instance (db.t4g.micro) at about **US$12 a month** in US East and **US$15** in Mumbai, for compute only, single zone. **Every figure below is an assumption** to be replaced with quotes from the providers' calculators:
- https://azure.microsoft.com/en-us/pricing/calculator/
- https://calculator.aws/#/addService/RDSPostgreSQL

| Monthly item (pilot, 3 clinics) | Assumption (USD a month) | Basis |
|---|---|---|
| API and web app, 2 small instances | 30–150 | Small managed container plan × 2 |
| Dashboard container | 10–60 | One small instance |
| Managed PostgreSQL with zone standby | 50–200 | Small burstable tier × 2 for the standby, plus 32–64 GB storage |
| Backups (copy to second region) | 5–20 | A few GB |
| Nightly and monthly ML jobs | 2–15 | Minutes of compute a day |
| Storage, secrets, monitoring and logs | 10–40 | Low volume |
| Network traffic out | 1–10 | Small pages and reports |
| **Hosting subtotal** | **about 110–495** | Midpoint roughly **US$250–300 a month** |
| Software licences | 0 | Python, PostgreSQL, FastAPI and Streamlit are open source; single sign-on usually comes with the Network's existing staff accounts |
| SMS reminders | Usage-based | Kept separate, as in Phase 3 (25,000 messages × $0.05 assumed) |
| Maintenance staff time | Largest real cost | About 0.1–0.2 full-time IT staff and 0.1 data analyst, budgeted in Phase 5 |

**Check against Phase 3:** the budget's $200 a month (6 months = $1,200) sits at the **low end** of this range. The corrected Phase 3 budget should show a range (about $1,200–2,400 for six months) and add a **yearly running-cost line** after the pilot.

## 6. Hosting risks and mitigation

| Risk | Mitigation |
|---|---|
| Regional cloud outage | Standby zone; backups in a second region; tested restore; paper fallback |
| Misconfiguration exposes data (for example, a public storage bucket) | Private networking; infrastructure defined in code and reviewed; provider security-posture alerts |
| Stolen staff password | Single sign-on with multi-factor authentication; alerts on unusual logins; short sessions |
| Cost overrun | Budgets and alerts at 50/80/100%; right-size after one month |
| Data stored in a non-permitted country | Region chosen after legal review; region-locking policy |
| Vendor lock-in | Standard parts (PostgreSQL, containers, FHIR), so the system can move between providers |
| Model or batch job fails silently | Job-completion alert; dashboard shows "scores last updated" time |

## 7. How it scales

| Stage | Clinics | Change |
|---|---|---|
| Pilot | 1–3 | As above |
| Network roll-out | Up to about 20 | Larger database size, 2–4 API instances, read replica for reports |
| Large network | 20+ | Split appointment storage by date range; regional read replicas; possibly a separate analytics store |

None of these steps changes the architecture; they change sizes and counts.
