# **Polygraph (PK) — Technical Design Document**

> *Version 1.0 — Draft for internal use*
> *Language: English (mixed Urdu visible on UI)*

# POLYGRAPH SYSTEM DESIGN

**Project:** Polygraph (PK) — National Misinformation Detection & Fact-Verification System  
**Document Type:** System Design Document (SDD)  
**Version:** 1.0 (Initial Draft)  
**Status:** Active — Implementation Stage  
**Maintainer:** [Your Name or Team Name]  
**Created:** 2025-11-03  
**Last Updated:** 2025-11-03  
**Repository Path:** `/docs/POLYGRAPH_SYSTEM_DESIGN.md`  

---

## Document Control

| Revision | Date | Author | Summary of Change |
|-----------|------|---------|-------------------|
| 1.0 | 2025-11-03 | [Your Name] | Initial system design draft — architecture, workflow, compliance, and deployment flow defined. |
| 1.1 | — | — | *(future: AI module architecture, Puppeteer automation tuning, or new verdict types)* |

---

## Purpose of this Document

This document defines the **overall architecture and functional flow** of the Polygraph (PK) system — including its purpose, scope, data lifecycle, human–AI verification pipeline, publication workflow, and operational governance.

It is intended for **developers, contributors, and technical volunteers** responsible for building or maintaining the platform.  
Separate *Technical Design Documents (TDDs)* may later describe component-level implementation (e.g., AI pipeline, card renderer, automation bots).

---

## **1. System Purpose**

Polygraph (PK) is an AI-assisted fact-verification system for Pakistan.
It collects misinformation reports from Facebook, X, TikTok, and WhatsApp; verifies them through a hybrid human–AI workflow; and publishes **verdict cards** (bilingual) with QR-linked reports.

The system’s mission: **“Make truth travel faster than lies.”**

---

## **2. High-Level Architecture**

```
 ┌────────────────────────────────────────────────────────────────────┐
 │                         POLYGRAPH (PK)                             │
 ├────────────────────────────────────────────────────────────────────┤
 │ 1. Intake Layer       | Telegram Bot | Web Form | Email | WhatsApp │
 │ 2. Data Layer         | PostgreSQL (Supabase) | Storage (Media)    │
 │ 3. Processing Layer   | FastAPI Workers | AI Modules | Schedulers  │
 │ 4. Verification Layer | Human Review Interface | Hold/Legal Queue  │
 │ 5. Publishing Layer   | Card Renderer | QR/Shortlink | Puppeteer   │
 │ 6. Presentation Layer | Static Website | Case Pages | Profiles     │
 │ 7. Monitoring Layer   | Dashboard | Logs | Metrics | Audits        │
 └────────────────────────────────────────────────────────────────────┘
```

**Primary Tech Stack**

| Component    | Technology                                           |
| ------------ | ---------------------------------------------------- |
| Backend API  | **FastAPI (Python 3.11)**                            |
| Database     | **PostgreSQL (Supabase)**                            |
| Storage      | Supabase Buckets (evidence/media)                    |
| Frontend     | Static Site (GitHub Pages, Tailwind CSS)             |
| Bot / Intake | Telegram Bot, Email Parser, Web Form                 |
| Automation   | Puppeteer (Node.js, safe mode)                       |
| AI           | spaCy + scikit-learn + pHash + sentence-transformers |
| Auth         | Supabase Auth (JWT / Roles)                          |

---

## **3. Core Modules Overview**

### **3.1 Intake Layer**

Handles all user-submitted content or mentions.

**Sources:**

* `@polygraph` mentions (X, Facebook, TikTok)
* Direct messages / web form / email
* WhatsApp forwards (manual copy)
* Uploaded screenshots/videos

**Process Flow:**

1. Receive submission
2. Extract platform, URL, reporter handle
3. Download and snapshot content
4. Fetch metadata (comments, shares, timestamp)
5. Create `case` record in PostgreSQL (`status = NEW`)

**Example JSON (Incoming):**

```json
{
  "platform": "facebook",
  "original_url": "https://fb.com/xyz",
  "reported_by": "@user123",
  "content_text": "Breaking: college guard assault case",
  "attachments": ["img001.jpg"],
  "timestamp": "2025-11-03T10:05:00+05:00"
}
```

---

### **3.2 AI Preprocessing Layer**

#### **Claim Extraction**

Use simple sentence-ranking + NER model to isolate statements.

```python
def extract_claims(text):
    doc = nlp(text)
    claims = [sent.text for sent in doc.sents if len(sent.text.split()) > 6]
    return claims[:3]  # limit to first 3 major claims
```

#### **Content Grouping**

Detect duplicates and reuploads.

* **Text similarity:** cosine on sentence embeddings (`sentence-transformers/all-MiniLM-L6-v2`)
* **Image/video:** perceptual hash (`imagehash.average_hash`)
* **Group logic:** same hash OR text sim > 0.85 → same cluster.

#### **Intensity Scoring**

```python
score = 0.35*velocity + 0.25*reach + 0.25*risk + 0.10*freshness + 0.05*recurrence
```

| Variable   | Description                                        |
| ---------- | -------------------------------------------------- |
| velocity   | rate of new comments/reposts                       |
| reach      | follower count / page subs                         |
| risk       | category weight (violence=3, politics=2, health=1) |
| freshness  | inverse hours since posted                         |
| recurrence | already-seen hoax pattern                          |

---

### **3.3 Verification Layer**

**Actors:** human reviewers (admins/volunteers)

Each claim moves through:

```
NEW → TRIAGED → GROUPED → ASSIGNED → VERIFYING → HOLD—LEGAL REVIEW → READY_TO_PUBLISH → PUBLISHED
```

**Reviewer Interface Features:**

* View post snapshot
* Reverse-image button (auto-upload to Google/TinEye)
* Quick metadata: original upload date, source links
* Verdict dropdown
* Confidence slider (0–100)
* Notes & rationale field
* Source attachments

**Verdict Labels:**

* TRUE
* FALSE
* MISLEADING / گمراہ کن
* UNVERIFIED
* OUT OF CONTEXT
* SATIRE
  *(customizable via settings table)*

---

### **3.4 Publishing Layer**

**Steps:**

1. Render detailed HTML report (case page)
2. Create short link (`p.gy/abc123`)
3. Generate QR code (Python `qrcode` library)
4. Render Verdict Card (1200×1200 PNG) using Pillow

**Card Data Model:**

```json
{
  "label": "MISLEADING / گمراہ کن",
  "claim": "Video shows 2025 student assault case",
  "rationale": "Footage from 2018, unrelated to event.",
  "confidence": 87,
  "shortlink": "p.gy/PG-23A1",
  "qr": "qr_pg23a1.png",
  "case_id": "PG-23A1",
  "timestamp": "2025-11-03T16:15:00+05:00",
  "method": ["Reverse Image", "Cross Source"],
  "appeals": "polygraph.pk/appeal",
  "sponsor": "None"
}
```

**Automated Posting:**

* Puppeteer script opens official Polygraph account.
* Posts card + text on page/wall.
* Replies under original post if allowed.
* If blocked → mark case `UNPOSTED`.

---

### **3.5 Notification Layer**

After publication:

* Reporter (user who mentioned) receives a reply/DM.
* Original poster tagged in official post.
* Status updated in database.

Example function:

```python
def notify_user(platform, handle, message):
    if platform == 'x':
        post_reply(handle, message)
    elif platform == 'facebook':
        send_page_reply(handle, message)
    else:
        log_unreachable(handle)
```

---

### **3.6 Recheck Scheduler**

Reopens case after 48 hours to catch updates.

Pseudocode:

```python
for case in cases.where(status=='PUBLISHED'):
    if (now - case.published_at) > timedelta(hours=48):
        enqueue_recheck(case.id)
```

When new evidence is added, previous verdict archived; card re-rendered with **“Updated Verdict”** banner.

---

### **3.7 Web Presentation Layer**

#### **Frontend Structure**

```
/ (Home)                 → live fake news alerts
/case/<id>               → full analysis report
/profile/<handle>        → poster stats
/submit                  → submission form
/methods                 → transparency page
/funding                 → sponsor and funders
/appeal                  → correction form
/legal                   → policy and red lines
```

#### **Profile Metrics**

* Evaluated posts total
* False/Misleading %
* Time to correction (avg hrs)
* Deletions w/o apology
* Topic pattern (pie chart)
* Political/religious inclination (declared or inferred tags)

---

### **3.8 Dashboard / Monitoring**

Metrics calculated daily:

```sql
SELECT percentile_cont(0.5)
WITHIN GROUP (ORDER BY (published_at - created_at))
FROM cases WHERE week = current_week;
```

Displayed KPIs:

* Median verification time
* Cases per week
* Debunk reach vs claim reach ratio
* Correction rate

---

## **4. Data Model**

### **4.1 Table: `cases`**

| Column       | Type      | Description       |
| ------------ | --------- | ----------------- |
| id           | UUID      | Primary Key       |
| platform     | TEXT      | facebook/x/tiktok |
| original_url | TEXT      | original link     |
| reported_by  | TEXT      | reporter handle   |
| author       | TEXT      | poster handle     |
| status       | TEXT      | case state        |
| posted_at    | TIMESTAMP | when posted       |
| intensity    | FLOAT     | 0–1 normalized    |
| metrics      | JSONB     | replies, reshares |
| created_at   | TIMESTAMP | default now       |

### **4.2 Table: `claims`**

| id | UUID |  |
| case_id | UUID FK |
| text | TEXT |
| entities | JSONB |
| verified | BOOLEAN |

### **4.3 Table: `verdicts`**

| case_id | UUID FK |
| label | TEXT |
| confidence | INT |
| rationale_short | TEXT |
| rationale_long | TEXT |
| sources | JSONB |
| reviewer_id | UUID FK |
| published_at | TIMESTAMP |

### **4.4 Table: `profiles`**

| handle | TEXT |
| platform | TEXT |
| follower_count | INT |
| stats | JSONB (false%, corrections, deletions) |

### **4.5 Table: `media`**

| case_id | UUID FK |
| type | TEXT |
| url | TEXT |
| hash | TEXT |
| p_hash | TEXT |
| ocr_text | TEXT |

### **4.6 Table: `appeals`**

| id | UUID |
| case_id | UUID |
| from_handle | TEXT |
| message | TEXT |
| status | TEXT |
| resolved_by | TEXT |
| resolution_note | TEXT |

---

## **5. Compliance & Legal Framework**

### **5.1 Defamation Risk**

* Describe content, not intent.
  Use “unsupported,” “contradicted,” “no primary evidence,” etc.
* Never infer motive or mental state.
* Public data = fair use; private info redacted.

### **5.2 Sensitive Cases (Red Lines)**

Mark as `HOLD—LEGAL REVIEW` if:

* Religious or blasphemy-related
* Active terrorism or national security operations
* Cases involving minors
* Sexual assault or domestic violence victims
* Active court proceedings

### **5.3 Evidence Retention**

* All snapshots, media, and links stored indefinitely.
* Metadata logged for every fetch.
* Tamper protection via timestamped hashes.

### **5.4 Transparency**

* Publish Methods, Corrections, and Funding pages publicly.
* Show sponsors on cards.
* Keep donor list accessible (or disclosed to auditors).

---

## **6. Deployment Guide**

### **6.1 Environment**

| Component           | Recommended Host                          |
| ------------------- | ----------------------------------------- |
| API / Worker        | Railway / Render (Python 3.11)            |
| DB / Storage / Auth | Supabase                                  |
| Website             | GitHub Pages                              |
| Automation Bot      | Local Node.js server (Puppeteer)          |
| Domain              | polygraph.pk + shortlink subdomain (p.gy) |

### **6.2 Steps**

```bash
# 1. clone repository
git clone https://github.com/PolygraphPK/system.git

# 2. set up virtual env
python -m venv venv && source venv/bin/activate

# 3. install deps
pip install -r requirements.txt

# 4. run migrations
alembic upgrade head

# 5. start FastAPI
uvicorn app.main:app --reload

# 6. run Puppeteer bot
cd puppeteer && npm install && node poster.js
```

**Environment Variables**

```
SUPABASE_URL=
SUPABASE_KEY=
POLYGRAPH_DOMAIN=https://polygraph.pk
SHORTENER_DOMAIN=https://p.gy
BOT_TOKEN_TELEGRAM=
FB_PAGE_TOKEN=
X_API_KEY=
```

---

## **7. AI Module Details (Tested & Stable)**

| Function           | Method                                                                           |
| ------------------ | -------------------------------------------------------------------------------- |
| Claim extraction   | `spaCy` sentence segmentation + keyword filter                                   |
| Text similarity    | `sentence-transformers/all-MiniLM-L6-v2`                                         |
| Image hashing      | `imagehash.average_hash()`                                                       |
| Video fingerprint  | `ffmpeg` keyframe sampling + pHash                                               |
| Confidence model   | Logistic regression on heuristic features (source count, corroboration, recency) |
| Language detection | `langdetect` (for Urdu/Pashto tagging)                                           |

---

## **8. Logging & Security**

* All actions logged (`actions` table).
* 2FA for all staff (via Supabase).
* Rate limits: max 2 concurrent Puppeteer sessions.
* Logs rotate weekly.
* No hard-coded credentials.

---

## **9. Roadmap**

| Phase | Goals                                           |
| ----- | ----------------------------------------------- |
| v1.0  | Core pipeline, 3 platforms, manual verification |
| v1.1  | Browser extension “Check with Polygraph”        |
| v1.2  | SMS short code integration                      |
| v1.3  | Media forensics (deepfake/audio)                |
| v2.0  | Public API for journalists & researchers        |

---

## **10. Appendices**

### **A. Color Codes**

| Label      | Color | Hex       |
| ---------- | ----- | --------- |
| TRUE       | Green | `#00C851` |
| FALSE      | Red   | `#FF4444` |
| MISLEADING | Amber | `#FFBB33` |
| UNVERIFIED | Grey  | `#AAAAAA` |

### **B. Folder Structure**

```
polygraph/
 ├── app/
 │    ├── main.py
 │    ├── models.py
 │    ├── routers/
 │    └── workers/
 ├── bots/
 │    └── telegram_bot.py
 ├── puppeteer/
 │    └── poster.js
 ├── web/
 │    └── index.html
 ├── docs/
 │    └── TECH_DESIGN.md
 └── requirements.txt
```

### **C. Open APIs**

| Endpoint             | Method | Description              |
| -------------------- | ------ | ------------------------ |
| `/intake`            | POST   | Receive claim submission |
| `/cases/{id}`        | GET    | Fetch case details       |
| `/publish/{id}`      | POST   | Render & publish verdict |
| `/notify/{id}`       | POST   | Notify users             |
| `/profiles/{handle}` | GET    | Profile summary          |

---

## **11. Ethical Statement**

Polygraph (PK) exists to protect the Pakistani public from misinformation while respecting privacy, religion, and law.
Every case is handled transparently, every correction publicized, and every piece of data open to audit.
Technology is a tool — **truth is the mission.**

---

---

## Document Footer

### Acknowledgments
Polygraph (PK) is a civic-tech initiative founded to strengthen Pakistan’s information integrity.  
This system design draws on contributions from open-source developers, journalists, and AI researchers who share a belief that truth must have infrastructure.

**Core Contributors**
- [Your Name] — System Architect  
- [Volunteer 1] — AI/Automation Engineer  
- [Volunteer 2] — Frontend & UI  
- [Reviewer(s)] — Fact-Checking Policy & Compliance  

*Add new contributors here as the project grows.*

---

### Version Tracking

| Version | Date | Summary |
|----------|------|----------|
| **1.0** | 2025-11-03 | Initial system design document created. |
| **Next** | — | Add microservice expansion, API Gateway design, and load-balancing strategy. |

---

### License & Usage

This document is released under the **Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)** license.  
You are free to copy, distribute, and adapt the material, provided that proper credit is given and any derivative works are shared under the same license.

For code examples contained herein, use the MIT License conventions unless otherwise noted in source files.

---

### Contact

For coordination, contributions, or security disclosures:  
📧 **contact@polygraph.pk**  
🌐 **https://polygraph.pk**

---

*End of Document*
