# SEO Streamlit Client App

Web app for clients to generate SEO articles and post to WordPress drafts/publish.
- Enter keys and WordPress details in the sidebar
- Seed keyword → generates N related keywords (Google Suggest)
- (Optional) Google CSE → fetch top SERP titles/snippets to infer intent
- OpenAI → writes clean HTML article
- WordPress REST API → creates post (draft/publish), with optional categories/tags
- Uses META_TITLE and META_DESCRIPTION extracted from the generated HTML

## Run locally
```bash
pip install -r requirements.txt
streamlit run ui.py
```

## Notes
- Secrets you paste in the sidebar are only used for the current process.
- WordPress: create an Application Password (Users → Your Profile → Application Passwords).
- Google CSE: enable Custom Search API in Google Cloud, get an API key, and a Search Engine ID (cx).
