Got it. Here’s your **complete, ready-to-publish technical design document** for `POLYGRAPH_TECHNICAL_DESIGN.md`.
It follows the same documentation style and tone as your System Design doc, but now dives into **specific technologies, frameworks, models, automation, APIs, and integration flow**.
This can sit alongside your system design in `/docs`.

---

markdown
# POLYGRAPH TECHNICAL DESIGN

**Project:** Polygraph (PK) — National Misinformation Detection & Fact-Verification System  
**Document Type:** Technical Design Document (TDD)  
**Version:** 1.0 (Initial Draft)  
**Status:** Active — Engineering Phase  
**Maintainer:** [Your Name or Team Name]  
**Created:** 2025-11-03  
**Last Updated:** 2025-11-03  
**Repository Path:** `/docs/POLYGRAPH_TECHNICAL_DESIGN.md`

---

## Document Control

| Revision | Date | Author | Summary of Change |
|-----------|------|--------|-------------------|
| 1.0 | 2025-11-03 | [Your Name] | Initial technical design — technology stack, module interactions, API specifications, automation architecture. |
| 1.1 | — | — | *(future: GPU inference pipeline, deepfake detection module, microservice separation)* |

---

## Purpose of this Document

This document defines the **technical architecture and implementation details** of Polygraph (PK).  
It translates the System Design blueprint into concrete engineering components — specifying frameworks, APIs, data schemas, AI pipelines, automation logic, and deployment methods.

It is written for **developers, AI engineers, automation specialists, and maintainers** responsible for implementation and scaling.

---

# 1. Overview

Polygraph (PK) is an AI-powered misinformation detection and verification platform.  
It integrates human reviewers, automation scripts, and machine learning models to assess social-media content, verify factual claims, and publish evidence-based verdicts.

The system operates on three core principles:

1. **Automation with Oversight** — AI performs triage and grouping; humans issue final verdicts.  
2. **Transparency** — All verdicts traceable with evidence and logs.  
3. **Safety** — Automation acts only under controlled, logged, reversible workflows.

---

# 2. System Architecture (Technical View)




           ┌──────────────────────────────┐
           │   Social Media Platforms     │
           │ (Facebook / X / TikTok / Web)│
           └─────────────┬────────────────┘
                         │  Mentions / URLs / Uploads
                         ▼


┌────────────────────────────────────────────────────────┐
│                    Intake Services                     │
│ Telegram Bot | Web Form | Email Parser | API Endpoint  │
└──────┬────────────────────────────┬────────────────────┘
│                            │
▼                            ▼
┌─────────────┐           ┌──────────────────┐
│ Case Queue  │           │ AI Preprocessor  │
│ PostgreSQL  │◄──────────┤ Claim Extractor  │
└─────────────┘           │ Similarity/Hash  │
│ Intensity Engine │
└──────────────────┘
│
▼
┌──────────────────────────┐
│ Human Review Interface   │
│ Verdict, Confidence, Log │
└──────────┬───────────────┘
▼
┌────────────────────────────────────┐
│ Publishing + Notification Layer     │
│ Card Renderer | QR/Shortlink | Bot  │
└────────────────┬────────────────────┘
▼
┌────────────────────────────────────┐
│ Static Website + Profiles + API     │
└────────────────────────────────────┘


---

# 3. Technology Stack

| Layer | Technology | Purpose |
|-------|-------------|----------|
| **Backend API** | FastAPI (Python 3.11) | REST endpoints, business logic |
| **Database** | PostgreSQL (Supabase) | Persistent storage |
| **File Storage** | Supabase Buckets | Media & evidence |
| **Frontend** | Static Site (React or vanilla HTML + Tailwind CSS) | Public interface |
| **Automation** | Puppeteer (Node.js) | Safe auto-posting & replies |
| **AI Processing** | Python: spaCy, sentence-transformers, scikit-learn, imagehash | NLP, similarity, pHash |
| **Messaging/Bot** | python-telegram-bot | Intake + reporter notifications |
| **Auth** | Supabase Auth (JWT Roles) | Admin, Reviewer, Publisher |
| **QR/Shortlinks** | Flask microservice (`p.gy`) | Redirect + analytics |
| **Logging** | JSON logs + Supabase storage | Audit & error tracking |

---

# 4. AI Processing Pipeline

### 4.1 Claim Extraction
Goal: Identify factual assertions in post text.

python
import spacy
nlp = spacy.load("en_core_web_sm")

def extract_claims(text):
    doc = nlp(text)
    return [sent.text for sent in doc.sents if len(sent.text.split()) > 6]


### 4.2 Language Detection

* Library: `langdetect`
* Tag: Urdu / English / Pashto
* Used for bilingual card generation.

### 4.3 Content Similarity

* Text embeddings via `sentence-transformers/all-MiniLM-L6-v2`
* Cosine similarity > 0.85 = same cluster.

### 4.4 Image/Video Duplication

* Perceptual hash using `imagehash`
* Video → keyframes via `ffmpeg` every 3s → hashed & compared.

### 4.5 Intensity Scoring

Formula determines review priority.

python
score = (
    0.35 * velocity +
    0.25 * reach +
    0.25 * risk +
    0.10 * freshness +
    0.05 * recurrence
)


### 4.6 Confidence Estimation

Model: Logistic regression trained on historical verdicts.

Features:

* number_of_sources
* corroboration_ratio
* claim_similarity_consistency
* reviewer_agreement

Output: 0–100 confidence used for display on verdict cards.

---

# 5. Backend API Design (FastAPI)

### 5.1 Routes

| Method | Endpoint              | Description                                 |
| ------ | --------------------- | ------------------------------------------- |
| `POST` | `/intake`             | Submit new case (URL, text, attachments)    |
| `GET`  | `/cases`              | Retrieve cases (filter by status, platform) |
| `GET`  | `/cases/{id}`         | Fetch single case detail                    |
| `POST` | `/cases/{id}/verdict` | Submit verdict                              |
| `POST` | `/publish/{id}`       | Publish verdict (generate card + post)      |
| `POST` | `/notify/{id}`        | Notify reporter/author                      |
| `GET`  | `/profiles/{handle}`  | Get profile stats                           |
| `POST` | `/appeals`            | Submit correction/appeal                    |

### 5.2 Authentication

Supabase JWT with role-based access:

* **admin** — all routes
* **reviewer** — read/write verdicts
* **publisher** — publish & notify
* **viewer** — read-only

JWT decoded per request middleware.

### 5.3 API Response Format

json
{
  "success": true,
  "data": {
    "case_id": "PG-2025-11-03-001",
    "status": "PUBLISHED",
    "verdict": "MISLEADING",
    "confidence": 87
  },
  "timestamp": "2025-11-03T12:00:00+05:00"
}


---

# 6. Automation Layer

### 6.1 Puppeteer Safe Mode

Purpose: post verdict cards on Facebook/X/TikTok.

**Rules**

* Max 2 concurrent sessions per platform.
* Random delay: 3–9 seconds between actions.
* Operating hours: 08:00–23:00 PKT.
* Avoid repeated identical comments.
* If blocked, set `status = UNPOSTED`.

### 6.2 Flow

javascript
async function postVerdict(platform, url, card, text) {
  await page.goto(url);
  await delay(random(3000,9000));
  await uploadImage(card);
  await page.type(".comment-box", text);
  await page.click(".submit");
}


---

# 7. Card Renderer & Shortlink Service

### 7.1 Renderer

* Library: Pillow + ReportLab
* Template: 1200x1200 square
* Mixed Urdu/English layout

**Sample Script**

python
from PIL import Image, ImageDraw, ImageFont

def render_card(data):
    img = Image.new("RGB", (1200,1200), color=(20,20,20))
    draw = ImageDraw.Draw(img)
    draw.text((40,40), data['label'], fill=data['color'], font=label_font)
    draw.text((40,200), data['claim'], fill="white", font=claim_font)
    draw.text((40,280), data['rationale'], fill="white", font=body_font)
    img.save(f"cards/{data['case_id']}.png")


### 7.2 Shortlink Generator

Flask microservice:

python
@app.route('/<key>')
def redirect_to_case(key):
    case = db.fetch_one("SELECT url FROM shortlinks WHERE key=%s", key)
    return redirect(case.url)


---

# 8. Web Frontend

### 8.1 Hosting

* **Static generation** via Astro or plain HTML
* Deployed on GitHub Pages
* Supabase REST API for dynamic data

### 8.2 Pages


/index.html          → Live Alerts
/case/<id>.html      → Full report
/profile/<handle>    → Influencer/journalist profile
/methods.html        → Verification policy
/funding.html        → Transparency page
/appeal.html         → User correction form


---

# 9. Compliance, Ethics & Security

### 9.1 Defamation & Privacy

* Describe claims, not intent.
* Avoid subjective terms (“pathological liar”).
* Public data = fair use; redact private victims.

### 9.2 Legal Hold

Mark as `HOLD—LEGAL REVIEW` if:

* Religious/blasphemy content
* Minors or sexual assault
* Active terrorism or court matters

### 9.3 Evidence Retention

* All media + metadata stored indefinitely.
* Checksums logged for integrity.
* Full audit trail in `actions` table.

### 9.4 Transparency

* Publish corrections policy.
* Sponsors shown on cards.
* Funders disclosed publicly or to auditors.

---

# 10. Deployment & Environment

### 10.1 Stack Overview

| Component         | Host                          |
| ----------------- | ----------------------------- |
| Backend (FastAPI) | Railway / Render              |
| Database          | Supabase (PostgreSQL)         |
| Storage           | Supabase Buckets              |
| Frontend          | GitHub Pages                  |
| Automation Bot    | Local or VPS Node.js          |
| Shortlink         | Flask microservice (same VPS) |

### 10.2 Environment Variables


SUPABASE_URL=
SUPABASE_KEY=
FB_PAGE_TOKEN=
X_API_KEY=
TIKTOK_SESSION=
TELEGRAM_BOT_TOKEN=
SHORTLINK_DOMAIN=https://p.gy


### 10.3 Deployment Steps

bash
# Backend
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Puppeteer
node puppeteer/poster.js

# Frontend
npm run build && git push origin main


---

# 11. Logging & Monitoring

* Structured logs (JSON → Supabase bucket)
* Error tracking via Sentry (optional)
* Health checks every 5 minutes
* Alerts on failed publications or Puppeteer bans

---

# 12. Roadmap

| Milestone | Target                                     |
| --------- | ------------------------------------------ |
| v1.0      | Core pipeline operational                  |
| v1.1      | Extension “Check with Polygraph”           |
| v1.2      | SMS gateway integration                    |
| v1.3      | Deepfake/audio detection module            |
| v2.0      | Distributed microservices + journalist API |

---

# 13. References

* [Supabase Documentation](https://supabase.com/docs)
* [FastAPI Docs](https://fastapi.tiangolo.com/)
* [Sentence-Transformers](https://www.sbert.net/)
* [imagehash](https://pypi.org/project/ImageHash/)
* [Puppeteer](https://pptr.dev/)

---

## Document Footer

### Acknowledgments

Polygraph (PK) is a civic-tech initiative founded to strengthen Pakistan’s information integrity.
This document was developed collaboratively by engineers, data scientists, and journalists dedicated to evidence-based public discourse.

**Core Contributors**

* [Your Name] — Lead Engineer & Architect
* [Volunteer 1] — ML & Automation
* [Volunteer 2] — Frontend Developer
* [Reviewer(s)] — Legal & Policy Advisor

---

### Version Tracking

| Version  | Date       | Summary                                                        |
| -------- | ---------- | -------------------------------------------------------------- |
| **1.0**  | 2025-11-03 | Initial technical design document created.                     |
| **Next** | —          | Add microservices, load balancing, and ML retraining strategy. |

---

### License & Usage

Released under **Creative Commons Attribution-ShareAlike 4.0 (CC BY-SA 4.0)**.
Code examples are MIT-licensed unless specified otherwise.

---

### Contact

📧 **[contact@polygraph.pk](mailto:contact@polygraph.pk)**
🌐 **[https://polygraph.pk](https://polygraph.pk)**

---

*End of Document*



---

