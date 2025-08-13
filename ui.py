import os, pandas as pd, streamlit as st
from app import generate_and_publish, test_wp_connection

st.set_page_config(page_title="SEO Client App", page_icon="📝", layout="centered")
st.title("📝 SEO Content → WordPress")

st.markdown("Δώσε τα στοιχεία στο sidebar. Το app ΔΕΝ αποθηκεύει κλειδιά.")

with st.sidebar:
    st.header("🔐 Κλειδιά & Ρυθμίσεις")
    OPENAI_API_KEY = st.text_input("OpenAI API Key", type="password")
    GOOGLE_CSE_KEY = st.text_input("Google CSE Key (optional)", type="password")
    GOOGLE_CSE_CX  = st.text_input("Google CSE CX (optional)", type="password")

    st.subheader("🌐 WordPress")
    WP_BASE_URL     = st.text_input("Base URL", placeholder="https://your-site.com")
    WP_USERNAME     = st.text_input("Username")
    WP_APP_PASSWORD = st.text_input("Application Password", type="password")

    # Apply to environment for this process
    if OPENAI_API_KEY: os.environ["OPENAI_API_KEY"] = OPENAI_API_KEY
    if GOOGLE_CSE_KEY: os.environ["GOOGLE_CSE_KEY"] = GOOGLE_CSE_KEY
    if GOOGLE_CSE_CX:  os.environ["GOOGLE_CSE_CX"]  = GOOGLE_CSE_CX
    if WP_BASE_URL:    os.environ["WP_BASE_URL"]    = WP_BASE_URL
    if WP_USERNAME:    os.environ["WP_USERNAME"]    = WP_USERNAME
    if WP_APP_PASSWORD:os.environ["WP_APP_PASSWORD"] = WP_APP_PASSWORD

    st.divider()
    st.subheader("🧭 SERP Targeting (optional)")
    col1, col2, col3 = st.columns(3)
    with col1:
        lr = st.text_input("lr (language)", value="")
    with col2:
        gl = st.text_input("gl (country code)", value="")
    with col3:
        cr = st.text_input("cr (country filter)", value="")

    st.caption("Παραδείγματα: lr=lang_el, gl=gr, cr=countryGR | ή lr=lang_en, gl=ch, cr=countryCH")

    st.divider()
    st.subheader("📝 Post Options")
    status = st.selectbox("Post status", ["draft", "publish"], index=0)
    categories = st.text_input("Categories (comma-separated)", "")
    tags = st.text_input("Tags (comma-separated)", "")
    use_meta_title = st.checkbox("Χρήση META_TITLE ως τίτλος", value=True)
    
    st.divider()
    st.subheader("🗣️ Γλώσσα & Μήκος")
    language = st.selectbox("Language", ["el", "en"], index=1)  # βάλε default ό,τι θες
    target_words = st.slider("Στόχος λέξεων", 600, 2000, 1200, step=100)


    st.divider()
    if st.button("🔌 Test WordPress Connection"):
        ok = test_wp_connection()
        st.success("OK! Σύνδεση με WordPress επιτυχής.") if ok else st.error("Αποτυχία σύνδεσης. Έλεγξε URL/credentials.")

st.subheader("⚙️ Εκτέλεση")
seed = st.text_input("🔎 Seed keyword", "best standing desk")
colA, colB = st.columns(2)
with colA:
    articles = st.slider("Άρθρα ανά run", 1, 5, 2)
with colB:
    use_serp = st.checkbox("Χρήση Google CSE για SERP intent", value=True)

if st.button("🚀 Generate"):
    required = ["OPENAI_API_KEY", "WP_BASE_URL", "WP_USERNAME", "WP_APP_PASSWORD"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        st.error("Λείπουν πεδία: " + ", ".join(missing))
    else:
        with st.status("Τρέχει η παραγωγή...", expanded=True) as status_box:
            try:
                
                
                
                results = generate_and_publish(
                    seed,
                    articles=articles,
                    use_serp=use_serp,
                    status=status,
                    categories=categories,
                    tags=tags,
                    use_meta_title=use_meta_title,
                    lr=(lr or None),
                    gl=(gl or None),
                    cr=(cr or None),
                    language=language,
                    target_words=target_words
                )
                
                status_box.update(label="Ολοκληρώθηκε ✔", state="complete")
            except Exception as e:
                st.error(f"Σφάλμα: {e}")
                results = []

        if results:
            st.success("Δημιουργήθηκαν posts στο WordPress.")
            df = pd.DataFrame(results)
            st.dataframe(df, use_container_width=True)
            st.markdown("**Links:**")
            for row in results:
                st.write(f"- {row['keyword']} → {row['link']}")




if st.button("🔎 Preview SERP"):
    if not (os.getenv("GOOGLE_CSE_KEY") and os.getenv("GOOGLE_CSE_CX")):
        st.error("Βάλε Google CSE Key/CX στο sidebar.")
    else:
        from app import test_serp
        snaps = test_serp(seed, lr=(lr or None), gl=(gl or None), cr=(cr or None))
        if not snaps:
            st.warning("Κανένα αποτέλεσμα (έλεγξε API key/CX/quotas).")
        else:
            for i, s in enumerate(snaps, 1):
                st.write(f"**{i}. {s['title']}**")
                st.caption(s.get("snippet",""))
                st.write(s.get("link",""))
