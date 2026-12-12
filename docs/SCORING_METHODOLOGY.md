# RoleFit Scoring Methodology (`rolefit_score_v1`)

RoleFit computes an explainable, deterministic alignment score (**RoleFit Score**) in Python (`backend/app/services/scoring_engine.py`). Large language models are never used to generate numerical scores; they are restricted to structured extraction and bounded semantic matching of unresolved requirements, with all claims validated against source text.

> **Advisory notice:** RoleFit Score is an advisory heuristic estimating alignment between a candidate's confirmed profile/resume and a supplied job description. It is **not** an empirical hiring probability and does **not** guarantee interviews or employer ATS acceptance.

## 1. Overall Formula and Default Weights

The overall RoleFit Score (`RFS`) is a weighted sum of four normalized components ($0$ to $100$):

$$\text{RFS} = 0.40 S + 0.25 E + 0.20 K + 0.15 A$$

| Component | Symbol | Default Weight | Assesses |
| --- | --- | --- | --- |
| Skills alignment | $S$ | `0.40` (40%) | Coverage of required & preferred technical skills |
| Experience alignment | $E$ | `0.25` (25%) | Non-overlapping employment duration & experience/education criteria |
| Keyword alignment | $K$ | `0.20` (20%) | Deduplicated job-specific keywords present in resume text |
| ATS readability heuristic | $A$ | `0.15` (15%) | Machine-readability & section structure from M3 parser output |

### Missing-Data Handling & Effective Weight Normalization

If a component has insufficient data to be scored meaningfully (for example, a job description lists no technical skills or no relevant keywords), that component is marked **Not assessable** (`null`) rather than silently assigned zero. Its weight is excluded from the denominator and the remaining applicable weights are normalized:

$$w_{\text{eff}, i} = \frac{w_i}{\sum_{j \in \text{assessed}} w_j}, \qquad \text{Adjusted RFS} = \sum_{i \in \text{assessed}} w_{\text{eff}, i} \cdot C_i$$

If no components are assessable, `overall_score` is `null` (`insufficient_evidence`). Both `default_weights` and `effective_weights` are persisted with every analysis.

## 2. Skill Normalization Rules (`SKILL_NORMALIZER_VERSION = "1.0"`)

`backend/app/services/skill_normalizer.py` normalizes case, whitespace, and punctuation using a conservative alias table (`JS` $\leftrightarrow$ `JavaScript`, `TS` $\leftrightarrow$ `TypeScript`, `Postgres` $\leftrightarrow$ `PostgreSQL`, `AWS` $\leftrightarrow$ `Amazon Web Services`, `CI` $\leftrightarrow$ `Continuous Integration`).

Protected distinctions are strictly preserved:
- `Java` $\neq$ `JavaScript`
- `C` $\neq$ `C++` $\neq$ `C#`
- `SQL` $\neq$ `NoSQL`
- `React` $\neq$ `React Native`

Text scanning uses token-boundary regexes rather than unrestricted substring matching, and conservative fuzzy matching (`SequenceMatcher >= 0.90` on tokens $\ge 4$ characters) skips protected distinct pairs.

## 3. Match Classification Values

Each requirement is classified via the hybrid 4-stage engine (`rolefit_match_v1`):

| Classification | Match Value ($v$) | Meaning |
| --- | --- | --- |
| `matched` | `1.0` | Supported by confirmed profile and present in resume |
| `underrepresented` | `1.0` (skills) | Supported in candidate records but under-emphasized in resume |
| `partial_match` | `0.5` | Related or partial evidence with an explicit gap |
| `not_evidenced` | `0.0` | No supporting evidence found (does not prove absence) |
| `not_assessable` | Excluded | Excluded from denominator and disclosed |

## 4. Component Scoring Formulas

### 4.1 Skills Alignment ($S$)
- **Requirement weights**: Required technical skill $w = 2.0$; Preferred technical skill $w = 1.0$.
- Alternative skills (e.g., `"PostgreSQL or MySQL"`) are grouped into a single requirement entry so matching either satisfies the requirement without double-counting.
- Equivalent requirements are deduplicated during JD grounding.

$$S = 100 \times \frac{\sum (w_r \cdot v_r)}{\sum w_r}$$

### 4.2 Experience Alignment ($E$)
- Sums **non-overlapping** intervals (in months) from `work_experience` and `internships` using sufficiently supported dates (`YYYY-MM`, `Month YYYY`, `YYYY`, `Present`). Overlapping intervals are merged via interval union so concurrent roles are not double-counted.
- **Projects are never counted as professional employment duration**; they serve only as separate competency evidence.
- If a job states an explicit numeric `minimum_experience_years` ($Y_{\min} > 0$), duration ratio is $\min(1.0, Y_{\text{candidate}} / Y_{\min}) \times 100$.
- If dates are ambiguous, duration is marked unknown rather than zero.
- For **fresher / entry-level roles** with no explicit years requirement, candidates with projects, internships, or experience are not penalized for lacking prior full-time employment.
- Experience, education, and certification requirement match values ($v \times 100$) are averaged with any applicable duration ratio.

### 4.3 Keyword Alignment ($K$)
- Deduplicates `relevant_keywords` by canonical normalized token so aliases are never counted twice.
- Checks token-boundary presence in `normalized_resume_text` (each unique keyword counts at most once, preventing keyword-stuffing rewards).
- Distinguishes **present in resume**, **supported in confirmed profile but absent from resume**, and **unsupported** (never recommending adding unsupported keywords).

$$K = 100 \times \frac{|\text{unique keywords present in resume}|}{|\text{unique JD keywords}|}$$

*(Intentional overlap: core technical skills also appear in `relevant_keywords` when they represent explicit resume phrasing, because $S$ measures candidate competency while $K$ measures resume terminology representation.)*

### 4.4 ATS / Document Readability Heuristic ($A$)
Measured strictly from M3 `ResumeExtraction` data (maximum 100 points):
1. **Machine-readable text**: $+35$ pts if not image-only and `char_count >= 150` ($+15$ pts if $1\text{–}149$ chars, $0$ if image-only).
2. **Recognizable section headings**: $+30$ pts if $\ge 3$ non-unclassified sections ($+15$ if $1\text{–}2$, $0$ if none).
3. **Core career sections**: $+20$ pts if at least one of `work_experience`, `internships`, `projects`, `education`, or `technical_skills` is detected.
4. **Low parser warnings**: $+15$ pts if $\le 1$ extraction warning ($+8$ if $2\text{–}3$, $0$ if $\ge 4$).

## 5. Interpretation Bands

| Score Range | Band | Label |
| --- | --- | --- |
| `85.00 – 100.00` | `strong_alignment` | Strong alignment |
| `70.00 – 84.99` | `good_alignment` | Good alignment |
| `50.00 – 69.99` | `moderate_alignment` | Moderate alignment |
| `< 50.00` | `limited_alignment` | Limited alignment |
| `null` | `insufficient_evidence` | Insufficient evidence |

## 6. Worked Scoring Example

Suppose a candidate has `Python` and `Postgres` in their confirmed profile, a project using `Python`, and a resume containing `"Skills\nPython, PostgreSQL\nProjects\nRoleFit Demo"` ($46$ chars, $2$ recognized sections, $0$ warnings).

Target job requires `Python` ($w=2$), `PostgreSQL` ($w=2$), `Docker` ($w=2$), prefers `Redis` ($w=1$), lists no minimum years, and has keywords `["Python", "PostgreSQL", "Postgres", "Docker"]`:
1. **Skills ($S$)**: `Python` ($1.0 \times 2$), `PostgreSQL` matched via `Postgres` alias ($1.0 \times 2$), `Docker` ($0$), `Redis` ($0$).  
   $$S = 100 \times \frac{2 + 2}{2 + 2 + 2 + 1} = \frac{400}{7} = 57.14$$
2. **Experience ($E$)**: Fresher role (no explicit years required) with project evidence $\rightarrow E = 100.00$.
3. **Keywords ($K$)**: Deduplicated keywords = `["Python", "PostgreSQL", "Docker"]` ($3$). Present in resume = `2`.  
   $$K = 100 \times \frac{2}{3} = 66.67$$
4. **ATS Readability ($A$)**: $15\text{ (text < 150 chars)} + 15\text{ (2 sections)} + 20\text{ (core section)} + 15\text{ (0 warnings)} = 65.00$.
5. **Overall RoleFit Score**:
   $$\text{RFS} = 0.40(57.14) + 0.25(100.00) + 0.20(66.67) + 0.15(65.00) = 22.856 + 25.000 + 13.334 + 9.750 = \mathbf{70.94}$$
   Band: **`good_alignment`**.

## 7. Reproducibility and Known Limitations

- Every analysis persists an immutable `candidate_profile_snapshot`, `job_requirements` reference, `source_fingerprint`, `matching_version`, and `scoring_version`. Editing the candidate profile later never mutates historical scores.
- Known limitations: deterministic keyword and alias matching reflects the conservative dictionary; semantic matching depends on the configured LLM's adherence to evidence rules (mitigated by Stage 4 excerpt validation); and empirical calibration against real hiring outcomes is future work outside M5.
