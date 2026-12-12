# AI strategy

AI capabilities are planned from M4 onward. Provider adapters for Groq and Gemini will implement a common server-side interface for typed generation. Settings will select the primary model and optional fallback. Fallback will apply to explicitly classified transient provider failures, after bounded retry and timeout handling. Authentication and configuration failures should surface directly.

## Structured generation

Each task will have a versioned prompt and output schema. Use native structured JSON output when the selected model supports it. Parse the response and validate it against the corresponding Pydantic model. Reject malformed responses and evidence references outside the candidate’s authorized data. Record the provider, model, prompt version, schema version, and request outcome with redacted operational metadata.

## Candidate evidence

Treat resumes, job descriptions, and candidate answers as untrusted content. Delimit them from instructions and limit each request to authorized evidence needed for its task. Require proposed claims to cite existing evidence. Use validation and user review to detect unsupported claims, with particular attention to metrics and qualifications. Do not infer candidate skills solely from a job description or introduce new candidate claims through phrasing changes. Surface insufficient evidence explicitly. Keep analysis scoring in deterministic application code with a versioned rubric.

AI-generated resume suggestions remain drafts until candidates review and approve changes. The original resume and previous approved versions remain available to the candidate.
