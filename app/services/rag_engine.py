import json
import math
import os
import re
import urllib.error
import urllib.request
from collections import Counter

TOKEN_RE = re.compile(r"[a-z0-9+#.]{2,}")
STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "will", "would", "can", "could", "should", "into",
    "about", "your", "our", "their", "they", "you", "all", "any", "not", "but",
    "who", "what", "when", "where", "which", "how", "more", "most", "some",
    "than", "then", "also", "been", "being", "over", "under", "each", "such",
}


def tokenize(text: str) -> list[str]:
    tokens = TOKEN_RE.findall((text or "").lower())
    return [t for t in tokens if t not in STOP_WORDS]


def chunk_text(text: str, chunk_size: int = 420, overlap: int = 80) -> list[str]:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if not clean:
        return []
    chunks = []
    start = 0
    while start < len(clean):
        end = min(len(clean), start + chunk_size)
        chunks.append(clean[start:end])
        if end == len(clean):
            break
        start = max(0, end - overlap)
    return chunks


def tfidf_cosine_scores(query: str, documents: list[str]) -> list[float]:
    """Compute TF-IDF cosine similarity between `query` and each document."""
    q_tokens = tokenize(query)
    if not q_tokens or not documents:
        return [0.0] * len(documents)

    doc_tokens_list = [tokenize(d) for d in documents]
    n_docs = len(doc_tokens_list)

    df = Counter()
    for tokens in doc_tokens_list:
        df.update(set(tokens))

    def build_vec(tokens: list[str]) -> dict[str, float]:
        tf = Counter(tokens)
        total = max(len(tokens), 1)
        vec = {}
        for term, count in tf.items():
            idf = math.log((n_docs + 1) / (df.get(term, 0) + 1)) + 1.0
            vec[term] = (count / total) * idf
        return vec

    q_vec = build_vec(q_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scores = []
    for tokens in doc_tokens_list:
        d_vec = build_vec(tokens)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
        dot = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
        scores.append(dot / (q_norm * d_norm))
    return scores


def call_optional_llm(system_prompt: str, user_prompt: str) -> tuple[str | None, str]:
    """Call OpenAI or Gemini REST API if configured in environment; otherwise return None."""
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if openai_key:
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        payload = json.dumps({
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.3,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {openai_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=18) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"].strip(), model
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError):
            pass

    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if gemini_key:
        model = os.environ.get("GEMINI_MODEL", "gemini-2.0-flash")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
        payload = json.dumps({
            "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
        }).encode("utf-8")
        req = urllib.request.Request(
            url, data=payload, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=18) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                text = data["candidates"][0]["content"]["parts"][0]["text"]
                return text.strip(), model
        except (urllib.error.URLError, KeyError, IndexError, TimeoutError):
            pass

    return None, "talentrank-local-rag-v1"


def search_candidate_chunks(query: str, applications: list, top_k: int = 8) -> list[dict]:
    """Perform semantic TF-IDF search over resume chunks and candidate profiles."""
    chunk_records = []
    for app in applications:
        cand = app.candidate
        resume = app.resume
        job = app.job
        skills = [es.skill.name for es in resume.extracted_skills]
        profile_header = (
            f"Candidate: {cand.full_name}. Position: {job.title}. "
            f"Experience: {float(cand.experience_years or 0):.1f} years. "
            f"Location: {cand.location or 'Unknown'}. "
            f"Skills: {', '.join(skills)}."
        )
        text_chunks = chunk_text(resume.extracted_text or "")
        if not text_chunks:
            text_chunks = [profile_header]

        for idx, chunk in enumerate(text_chunks):
            chunk_records.append({
                "application_id": app.id,
                "candidate_name": cand.full_name,
                "job_title": job.title,
                "location": cand.location or "Remote",
                "experience_years": float(cand.experience_years or 0),
                "skills": skills,
                "match_score": float(app.keyword_match_score or 0),
                "chunk_index": idx + 1,
                "snippet": chunk,
                "searchable_text": f"{profile_header} {chunk}",
            })

    if not chunk_records:
        return []

    sims = tfidf_cosine_scores(query, [r["searchable_text"] for r in chunk_records])
    q_terms = set(tokenize(query))

    results = []
    for rec, sim in zip(chunk_records, sims):
        chunk_terms = set(tokenize(rec["searchable_text"]))
        overlap_terms = sorted(q_terms & chunk_terms)
        # Boost slightly if exact query keywords hit
        boosted = min(0.99, sim * 0.85 + (len(overlap_terms) / max(len(q_terms), 1)) * 0.25)
        if boosted > 0.03:
            rec_copy = dict(rec)
            rec_copy["relevance_pct"] = round(boosted * 100, 1)
            rec_copy["matched_terms"] = overlap_terms
            rec_copy.pop("searchable_text", None)
            results.append(rec_copy)

    results.sort(key=lambda x: (x["relevance_pct"], x["match_score"]), reverse=True)
    return results[:top_k]


def generate_chat_response(query: str, applications: list, job_filter_title: str = "All Positions") -> tuple[str, list[dict], str]:
    """Answer a recruiter's natural-language question using retrieved CV evidence."""
    if not applications:
        return (
            "There are no analyzed candidate CVs in this scope yet. Upload CVs or seed sample candidates to start querying.",
            [],
            "talentrank-local-rag-v1",
        )

    retrieved = search_candidate_chunks(query, applications, top_k=5)
    # Always include top-ranked candidates as fallback context if query is broad (e.g. "who are the top 3 candidates?")
    sorted_apps = sorted(applications, key=lambda a: float(a.keyword_match_score or 0), reverse=True)
    top_context = []
    for rank, app in enumerate(sorted_apps[:5], start=1):
        skills = [es.skill.name for es in app.resume.extracted_skills]
        analysis = app.resume.analyses[-1] if app.resume.analyses else None
        top_context.append({
            "rank": rank,
            "application_id": app.id,
            "name": app.candidate.full_name,
            "job": app.job.title,
            "experience": float(app.candidate.experience_years or 0),
            "location": app.candidate.location or "Unknown",
            "score": float(app.keyword_match_score or 0),
            "skills": skills,
            "summary": analysis.summary if analysis else "",
        })

    context_blob = json.dumps({"top_candidates": top_context, "rag_chunks": retrieved}, indent=2)
    system_prompt = (
        "You are TalentRank AI, an expert technical & HR recruitment assistant. "
        "Answer strictly using the candidate data provided. Be concise, structured, and cite exact match scores and skills."
    )
    user_prompt = f"Scope: {job_filter_title}\nQuestion: {query}\n\nCandidate Evidence:\n{context_blob}"
    llm_answer, model_used = call_optional_llm(system_prompt, user_prompt)

    # Deduplicate retrieved RAG chunks by application_id for source chips
    dedup_sources = []
    seen_app_ids = set()
    for r in retrieved:
        if r["application_id"] in seen_app_ids:
            continue
        seen_app_ids.add(r["application_id"])
        dedup_sources.append({
            "application_id": r["application_id"],
            "candidate_name": r["candidate_name"],
            "job_title": r["job_title"],
            "relevance_pct": r["relevance_pct"],
            "match_score": r["match_score"],
            "snippet": r["snippet"][:180],
        })
        if len(dedup_sources) >= 4:
            break

    top_sources = [
        {
            "application_id": c["application_id"],
            "candidate_name": c["name"],
            "job_title": c["job"],
            "relevance_pct": c["score"],
            "match_score": c["score"],
            "snippet": c["summary"][:180] or f"Skills: {', '.join(c['skills'][:6])}",
        }
        for c in top_context
    ]

    if llm_answer:
        return llm_answer, (dedup_sources or top_sources[:3]), model_used

    # Deterministic structured response when running locally without an external LLM key
    q_lower = query.lower()
    count_match = re.search(r"\btop\s+(\d+)\b", q_lower)
    if count_match:
        requested_n = max(1, min(5, int(count_match.group(1))))
    elif "compare" in q_lower:
        requested_n = 2
    else:
        requested_n = 3

    lines = []
    if any(w in q_lower for w in ("compare", "top", "best", "rank", "recommend", "shortlist")):
        chosen = top_context[:requested_n]
        if "compare" in q_lower and len(chosen) >= 2:
            c1, c2 = chosen[0], chosen[1]
            s1, s2 = set(c1["skills"]), set(c2["skills"])
            shared = sorted(s1 & s2)
            lines.append(f"Comparison of the top {len(chosen)} candidates for {job_filter_title}:")
            for c in chosen:
                lines.append(
                    f"- #{c['rank']} {c['name']} ({c['score']:.0f}% Match) — "
                    f"{c['experience']:.1f} yrs exp, {c['location']}. "
                    f"Skills: {', '.join(c['skills'][:5]) or 'General'}."
                )
            lines.append(
                f"Summary: {c1['name']} leads by {c1['score'] - c2['score']:.0f}% match score"
                + (f"; shared skills include {', '.join(shared[:4])}." if shared else ".")
            )
        else:
            lines.append(f"Top {len(chosen)} candidates for {job_filter_title} based on AI match scoring:")
            for c in chosen:
                lines.append(
                    f"- #{c['rank']} {c['name']} ({c['score']:.0f}% Match) — {c['experience']:.1f} yrs exp, "
                    f"{c['location']}. Key skills: {', '.join(c['skills'][:5]) or 'General'}."
                )
        sources = top_sources[:len(chosen)]
    elif dedup_sources:
        lines.append(f"Found {len(dedup_sources)} matching candidates for your query:")
        for r in dedup_sources:
            lines.append(
                f"- {r['candidate_name']} ({r['match_score']:.0f}% Match, {r['relevance_pct']:.0f}% RAG relevance) "
                f"— {r['snippet'][:150]}..."
            )
        sources = dedup_sources
    else:
        chosen = top_context[:3]
        lines.append(f"Summary across {len(applications)} analyzed candidates ({job_filter_title}):")
        for c in chosen:
            lines.append(f"- {c['name']}: {c['score']:.0f}% match ({', '.join(c['skills'][:4])})")
        sources = top_sources[:len(chosen)]

    return "\n".join(lines), sources, model_used
