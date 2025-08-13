import os, base64, requests, json, re
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv
load_dotenv()

def _env(k: str, default: Optional[str]=None):
    v = os.getenv(k)
    return v if (v is not None and v != "") else default

# -------------------- Keyword discovery (free) --------------------
def google_suggest(seed: str, limit: int = 5) -> List[str]:
    try:
        r = requests.get(
            "https://suggestqueries.google.com/complete/search",
            params={"client": "firefox", "q": seed},
            timeout=20,
        )
        r.raise_for_status()
        suggestions = r.json()[1]
        out = [seed]
        for s in suggestions:
            if s.lower() != seed.lower():
                out.append(s)
            if len(out) >= limit:
                break
        return out
    except Exception:
        return [seed]

# -------------------- SERP via Google CSE (optional) --------------------
def serp_snapshots(query: str, top: int = 5, lr: str=None, gl: str=None, cr: str=None) -> List[Dict[str,str]]:
    key = _env("GOOGLE_CSE_KEY")
    cx  = _env("GOOGLE_CSE_CX")
    if not (key and cx):
        return []
    params = {"key": key, "cx": cx, "q": query, "num": top}
    if lr: params["lr"] = lr
    if gl: params["gl"] = gl
    if cr: params["cr"] = cr
    r = requests.get("https://www.googleapis.com/customsearch/v1", params=params, timeout=30)
    r.raise_for_status()
    items = r.json().get("items", [])[:top]
    # <-- τώρα κρατάμε και το link
    return [{"title": i.get("title",""), "snippet": i.get("snippet",""), "link": i.get("link","")} for i in items]


def infer_intent(snaps: List[Dict[str,str]]) -> str:
    if not snaps: 
        return "informational"
    text = " | ".join(f"{s.get('title','')} {s.get('snippet','')}" for s in snaps).lower()
    info_signals = ["how to", "guide", "tutorial", "what is", "definition", "steps", "learn", "πώς να", "οδηγός", "τι είναι", "βήματα"]
    comm_signals = ["best", "vs", "review", "compare", "price", "discount", "deal", "top", "καλύτερο", "σύγκριση", "κριτική", "τιμή", "φθηνό"]
    info_score = sum(text.count(w) for w in info_signals)
    comm_score = sum(text.count(w) for w in comm_signals)
    if info_score == comm_score == 0:
        return "informational"
    if info_score > 0 and comm_score > 0:
        return "mixed" if abs(info_score - comm_score) <= 2 else ("informational" if info_score > comm_score else "commercial")
    return "informational" if info_score > comm_score else "commercial"

# -------------------- OpenAI writer --------------------
def openai_write(keyword: str, intent: str, serp_ctx: List[Dict[str,str]], 
                 language: str = "en", target_words: int = 1200) -> str:
    api_key = _env("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing OPENAI_API_KEY")

    # Φτιάξε σύντομη λιστα πηγών από τα CSE αποτελέσματα (τίτλος + url)
    sources_text = "\n".join([f"- {s.get('title','').strip()}: {s.get('link','').strip()}" for s in serp_ctx if s.get("link")])

    sys_prompt = (
        "You are a senior SEO editor. Produce ORIGINAL, accurate, well-structured long-form content in clean HTML "
        "(use <h1>, <h2>, <h3>, <p>, <ul>, <li>, <table>, <thead>, <tbody>, <tr>, <td>, <strong>, <em>). "
        "Do NOT use inline styles. Expand bullets into full paragraphs. No placeholders."
    )

    user_prompt = f"""
Write a comprehensive article in LANGUAGE="{language}" of about {target_words} words.

Topic/Keyword: "{keyword}"
Search Intent: {intent}

SERP context (titles/snippets/links):
{json.dumps(serp_ctx, ensure_ascii=False)}

Requirements:
- <h1> with the exact keyword.
- Intro paragraph (max 120 words) explaining what the reader will learn.
- 4–7 <h2> sections. Each section MUST include at least one full paragraph (<p>) beyond any list.
- Where relevant, include ONE comparison <table> with realistic fields (e.g., Model, Height Range, Desktop Size, Weight Capacity, Price Range) and 3–5 rows. Avoid fabrications; if uncertain, write "varies" or "check manufacturer".
- A dedicated <h2> Pros & Cons with <ul><li> lists and a short paragraph summary.
- A dedicated <h2> Common Mistakes & How to Avoid Them with explicit actionable tips.
- A <h2> Buying Guide or How-To (step-by-step) section in paragraphs.
- 4–6 FAQs using <h3>Question</h3><p>Answer</p>.
- A short <h2>Conclusion</h2> (2–4 sentences).

Meta (HTML comments at the END):
<!-- META_TITLE: concise ≤ 60 chars, include keyword naturally -->
<!-- META_DESCRIPTION: ≤ 155 chars, compelling and truthful -->

Sources (HTML at the END):
<h2>Sources</h2>
<ul>
{''.join([f'<li><a href="{s.get("link","")}" rel="nofollow noopener" target="_blank">{s.get("title","")}</a></li>' for s in serp_ctx if s.get("link")])}
</ul>

Rules:
- Use neutral, evidence-based tone (E-E-A-T).
- No hallucinated specs; prefer cautious wording ("approx.", "varies") if not sure.
- Do NOT copy text from sources; synthesize in your own words.
"""

    headers = {"Authorization": f"Bearer {api_key}"}
    payload = {
        "model": "gpt-3.5-turbo",  # μπορείς να το αλλάξεις σε gpt-4o για ακόμη πιο πλούσιο κείμενο
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": user_prompt},
        ],
        # προαιρετικά: "max_tokens": 2000
    }
    r = requests.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload, timeout=90)
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


# -------------------- WordPress helpers --------------------
def _wp_base() -> str:
    base = _env("WP_BASE_URL")
    if not base:
        raise RuntimeError("Missing WP_BASE_URL")
    return base.rstrip("/")

def _wp_auth_header() -> Dict[str,str]:
    user = _env("WP_USERNAME")
    app  = _env("WP_APP_PASSWORD")
    if not (user and app):
        raise RuntimeError("Missing WP_USERNAME or WP_APP_PASSWORD")
    token = base64.b64encode(f"{user}:{app}".encode()).decode()
    return {"Authorization": f"Basic {token}"}

def wp_find_or_create_term(name: str, taxonomy: str) -> Optional[int]:
    if not name: 
        return None
    base = _wp_base()
    hdrs = _wp_auth_header()
    # search existing
    r = requests.get(f"{base}/wp-json/wp/v2/{taxonomy}", headers=hdrs, params={"search": name, "per_page": 100}, timeout=30)
    r.raise_for_status()
    for item in r.json():
        if item.get("name","").strip().lower() == name.strip().lower():
            return item.get("id")
    # create new
    r = requests.post(f"{base}/wp-json/wp/v2/{taxonomy}", headers=hdrs, json={"name": name}, timeout=30)
    r.raise_for_status()
    return r.json().get("id")

def wp_resolve_term_ids(csv_names: str, taxonomy: str) -> List[int]:
    if not csv_names:
        return []
    names = [n.strip() for n in csv_names.split(",") if n.strip()]
    ids = []
    for n in names:
        try:
            tid = wp_find_or_create_term(n, taxonomy)
            if tid: ids.append(tid)
        except Exception:
            pass
    return ids

def extract_meta(html: str):
    m_title = re.search(r'<!--\s*META_TITLE:\s*(.*?)\s*-->', html, flags=re.I|re.S)
    m_desc  = re.search(r'<!--\s*META_DESCRIPTION:\s*(.*?)\s*-->', html, flags=re.I|re.S)
    title = m_title.group(1).strip() if m_title else None
    desc  = m_desc.group(1).strip() if m_desc else None
    return title, desc

def wp_publish(title: str, html: str, status: str = "draft",
               categories_csv: str = "", tags_csv: str = "", excerpt: str = None) -> str:
    base = _wp_base()
    payload = {"title": title, "content": html, "status": status}
    cat_ids = wp_resolve_term_ids(categories_csv, "categories")
    tag_ids = wp_resolve_term_ids(tags_csv, "tags")
    if cat_ids: payload["categories"] = cat_ids
    if tag_ids: payload["tags"] = tag_ids
    if excerpt: payload["excerpt"] = excerpt

    r = requests.post(f"{base}/wp-json/wp/v2/posts", headers=_wp_auth_header(), json=payload, timeout=30)
    r.raise_for_status()
    return r.json().get("link", "")

# -------------------- Pipeline --------------------
def generate_and_publish(seed: str, articles: int = 2, use_serp: bool = True,
                         status: str = "draft", categories: str = "", tags: str = "",
                         use_meta_title: bool = True, lr: str=None, gl: str=None, cr: str=None,
                         language: str = "en", target_words: int = 1200):
    results: List[Dict[str, Any]] = []
    keywords = google_suggest(seed, limit=articles)
    for kw in keywords:
        serp = serp_snapshots(kw, top=5, lr=lr, gl=gl, cr=cr) if use_serp else []
        intent = infer_intent(serp)
        html = openai_write(kw, intent, serp, language=language, target_words=target_words)
        meta_title, meta_desc = extract_meta(html)
        title = (meta_title if (use_meta_title and meta_title) else f"{kw} – Complete Guide")
        link = wp_publish(title, html, status=status, categories_csv=categories, tags_csv=tags, excerpt=meta_desc)
        results.append({"keyword": kw, "intent": intent, "link": link})
    return results


def test_wp_connection() -> bool:
    try:
        base = _wp_base()
        r = requests.get(f"{base}/wp-json/wp/v2/users/me", headers=_wp_auth_header(), params={"context":"edit"}, timeout=20)
        return r.status_code == 200
    except Exception:
        return False
        
        
        
        
def test_serp(query: str, lr=None, gl=None, cr=None):
    snaps = serp_snapshots(query, top=5, lr=lr, gl=gl, cr=cr)
    return snaps  # [{title, snippet, link}, ...]

