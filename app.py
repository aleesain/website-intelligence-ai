import os
import streamlit as st
from dotenv import load_dotenv
from supabase import create_client, Client
import json

load_dotenv()
st.set_page_config(page_title="Website Intelligence AI", page_icon="◈", layout="wide")

def get_secret(name, default=""):
    try:
        return st.secrets.get(name, os.getenv(name, default))
    except Exception:
        return os.getenv(name, default)

SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_ANON_KEY = get_secret("SUPABASE_ANON_KEY")
GEMINI_API_KEY = get_secret("GEMINI_API_KEY")
GEMINI_MODEL = get_secret("GEMINI_MODEL", "gemini-3.5-flash-lite")

st.markdown("""
<style>
:root { color-scheme: dark; }
.stApp { background: #0b1020; color: #e7eaf2; }
section[data-testid="stSidebar"] { background: #10182b; border-right: 1px solid #26334c; }
.block-container { padding-top: 2rem; max-width: 1400px; }
[data-testid="stMetric"] { background: #131e33; border: 1px solid #263752; padding: 18px; border-radius: 14px; }
div.stButton > button { border-radius: 9px; }
.wia-card { background: linear-gradient(145deg,#151f35,#10182a); border: 1px solid #293954; border-radius: 16px; padding: 20px; }
.wia-muted { color: #9ba9c2; }
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def supabase_client():
    if not SUPABASE_URL or not SUPABASE_ANON_KEY:
        return None
    return create_client(SUPABASE_URL, SUPABASE_ANON_KEY)

db = supabase_client()

def logout():
    st.session_state.pop("auth_session", None)
    st.session_state.pop("auth_user", None)
    st.rerun()

st.sidebar.title("◈ Website Intelligence")
st.sidebar.caption("AGENCY WORKSPACE · 2.0")
if not db:
    st.error("Supabase is not configured. Add SUPABASE_URL and SUPABASE_ANON_KEY to Streamlit Secrets.")
    st.info("See README.md and database/schema.sql in the project package.")
    st.stop()

if "auth_user" not in st.session_state:
    st.title("Welcome to Website Intelligence AI")
    st.caption("Sign in to your agency workspace or create your agency account.")
    tab_login, tab_signup = st.tabs(["Sign in", "Create account"])
    with tab_login:
        with st.form("login_form"):
            email = st.text_input("Work email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in", use_container_width=True)
        if submitted:
            try:
                result = db.auth.sign_in_with_password({"email": email, "password": password})
                st.session_state["auth_user"] = result.user
                st.session_state["auth_session"] = result.session
                st.rerun()
            except Exception as exc:
                st.error(f"Sign-in failed: {exc}")
    with tab_signup:
        with st.form("signup_form"):
            agency_name = st.text_input("Agency name")
            name = st.text_input("Your name")
            email_new = st.text_input("Work email", key="signup_email")
            password_new = st.text_input("Password (at least 8 characters)", type="password", key="signup_password")
            created = st.form_submit_button("Create agency account", use_container_width=True)
        if created:
            if not agency_name.strip() or not name.strip() or len(password_new) < 8:
                st.warning("Enter your agency name, your name, and a password of at least 8 characters.")
            else:
                try:
                    result = db.auth.sign_up({
                        "email": email_new,
                        "password": password_new,
                        "options": {"data": {"full_name": name, "agency_name": agency_name}}
                    })
                    if result.session:
                        st.session_state["auth_user"] = result.user
                        st.session_state["auth_session"] = result.session
                        st.success("Your account is ready.")
                        st.rerun()
                    else:
                        st.success("Account created. Check your email to confirm, then sign in.")
                except Exception as exc:
                    st.error(f"Account creation failed: {exc}")
    st.stop()

user = st.session_state["auth_user"]
session = st.session_state.get("auth_session")
if session:
    try:
        db.postgrest.auth(session.access_token)
    except Exception:
        pass

st.sidebar.success(user.email or "Signed in")
if st.sidebar.button("Sign out", use_container_width=True):
    logout()

page = st.sidebar.radio("Workspace", ["Dashboard", "Clients", "Website Analyzer", "Audit History", "Settings"])
st.sidebar.divider()
st.sidebar.caption("Powered by Gemini · Secured by Supabase")

def fetch_clients():
    return db.table("clients").select("*").order("created_at", desc=True).execute().data

def fetch_websites():
    return db.table("websites").select("id, client_id, url, label, created_at").order("created_at", desc=True).execute().data

def fetch_profile():
    rows = db.table("profiles").select("*").eq("id", user.id).limit(1).execute().data
    return rows[0] if rows else {}

def branded_pdf(result, brand_name, footer_text, brand_color):
    from io import BytesIO
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
    from xml.sax.saxutils import escape

    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm,
                            topMargin=20*mm, bottomMargin=18*mm, title="Website Intelligence Report")
    styles = getSampleStyleSheet()
    accent = colors.HexColor(brand_color if brand_color else "#3157D5")
    styles.add(ParagraphStyle(name="BrandTitle", parent=styles["Title"], textColor=accent, alignment=TA_LEFT, spaceAfter=5))
    styles.add(ParagraphStyle(name="Section", parent=styles["Heading2"], textColor=accent, spaceBefore=12, spaceAfter=5))
    story = []
    report = result.get("report", {})
    safe = lambda value: escape(str(value or "—"))
    story.append(Paragraph(safe(brand_name), styles["BrandTitle"]))
    story.append(Paragraph("Website Intelligence Report", styles["Heading1"]))
    story.append(Paragraph(f"Client: {safe(result.get('client_name'))}<br/>Website: {safe(result.get('website_url'))}<br/>Report date: {safe(result.get('created_at') or 'Just generated')}", styles["BodyText"]))
    story.append(Spacer(1, 10))
    story.append(Paragraph(f"SEO checklist score: {result.get('seo_score', 0)}%  |  Pages analyzed: {len(result.get('pages', []))}", styles["Heading2"]))
    for key, label in [("business_overview","Business overview"),("industry","Industry"),("website_type","Website type"),("business_model","Business model"),("products_services","Products and services"),("target_audience","Target audience"),("strengths","Strengths"),("weaknesses","Potential weaknesses"),("opportunities","Opportunities"),("competitor_search_terms","Suggested competitor search terms")]:
        value = report.get(key)
        if value:
            story.append(Paragraph(label, styles["Section"]))
            story.append(Paragraph(safe(value).replace("\n", "<br/>"), styles["BodyText"]))
    story.append(Paragraph("SEO checklist", styles["Section"]))
    checks = result.get("seo", {}).get("checks", [])
    table_data = [["Check", "Status", "Details"]]
    for item in checks:
        table_data.append([safe(item.get("Check") or item.get("Item") or item.get("check")), safe(item.get("Status") or item.get("status")), safe(item.get("Details") or item.get("Recommendation") or item.get("details"))])
    if len(table_data) > 1:
        table = Table(table_data, repeatRows=1, colWidths=[48*mm, 22*mm, 100*mm])
        table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),accent),("TEXTCOLOR",(0,0),(-1,0),colors.white),("GRID",(0,0),(-1,-1),0.35,colors.lightgrey),("VALIGN",(0,0),(-1,-1),"TOP"),("FONTSIZE",(0,0),(-1,-1),8),("PADDING",(0,0),(-1,-1),5)]))
        story.append(table)
    contacts = result.get("contacts", {})
    story.append(Paragraph("Contact information", styles["Section"]))
    story.append(Paragraph("Emails: " + safe(", ".join(contacts.get("emails", []))) + "<br/>Phones: " + safe(", ".join(contacts.get("phones", []))) + "<br/>Social profiles: " + safe(", ".join(contacts.get("social_links", []))), styles["BodyText"]))
    story.append(Paragraph("Detected technologies", styles["Section"]))
    story.append(Paragraph(safe(", ".join(result.get("technologies", [])) if isinstance(result.get("technologies"), list) else result.get("technologies")), styles["BodyText"]))
    def page_footer(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(accent)
        canvas.setLineWidth(1)
        canvas.line(18*mm, 13*mm, A4[0]-18*mm, 13*mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.grey)
        canvas.drawString(18*mm, 8*mm, footer_text or brand_name)
        canvas.drawRightString(A4[0]-18*mm, 8*mm, f"Page {doc.page}")
        canvas.restoreState()
    doc.build(story, onFirstPage=page_footer, onLaterPages=page_footer)
    return buffer.getvalue()

if page == "Dashboard":
    st.title("Agency overview")
    st.caption("Your agency's website intelligence workspace.")
    try:
        clients = fetch_clients()
        websites = fetch_websites()
        audits = db.table("audits").select("id, created_at, status").order("created_at", desc=True).limit(100).execute().data
        c1, c2, c3 = st.columns(3)
        c1.metric("Clients", len(clients))
        c2.metric("Tracked websites", len(websites))
        c3.metric("Recent audits", len(audits))
        st.subheader("Recently added clients")
        if clients:
            st.dataframe([{"Client": c["name"], "Company": c.get("company_name") or "—",
                           "Email": c.get("email") or "—", "Added": c.get("created_at", "")[:10]} for c in clients[:8]],
                         use_container_width=True, hide_index=True)
        else:
            st.info("Your workspace is ready. Add your first client from the Clients page.")
        st.subheader("Recent audit activity")
        if audits:
            st.dataframe([{"Status": a.get("status", "saved"), "Created": a.get("created_at", "")[:19]} for a in audits],
                         use_container_width=True, hide_index=True)
        else:
            st.caption("No saved audits yet. Existing analyzer integration is the next connection step.")
    except Exception as exc:
        st.error(f"Could not load workspace data: {exc}")
        st.caption("Check that database/schema.sql has been run in your Supabase project.")

elif page == "Clients":
    st.title("Client management")
    st.caption("Organize client accounts and the websites you manage for them.")
    with st.expander("＋ Add a new client", expanded=False):
        with st.form("add_client"):
            name = st.text_input("Client contact name *")
            company = st.text_input("Company / brand")
            email = st.text_input("Email")
            phone = st.text_input("Phone")
            notes = st.text_area("Internal notes")
            website = st.text_input("Primary website (optional)", placeholder="https://example.com")
            save = st.form_submit_button("Save client", use_container_width=True)
        if save:
            if not name.strip():
                st.warning("Client contact name is required.")
            else:
                try:
                    row = db.table("clients").insert({
                        "name": name.strip(), "company_name": company.strip() or None,
                        "email": email.strip() or None, "phone": phone.strip() or None,
                        "notes": notes.strip() or None
                    }).execute().data[0]
                    if website.strip():
                        db.table("websites").insert({
                            "client_id": row["id"], "url": website.strip(), "label": "Primary website"
                        }).execute()
                    st.success("Client saved.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"Could not save client: {exc}")
    try:
        clients = fetch_clients()
        websites = fetch_websites()
        website_map = {}
        for site in websites:
            website_map.setdefault(site["client_id"], []).append(site)
        search = st.text_input("Search clients", placeholder="Search by name, company or email")
        filtered = [c for c in clients if search.lower() in " ".join([
            c.get("name") or "", c.get("company_name") or "", c.get("email") or ""
        ]).lower()]
        st.caption(f"{len(filtered)} client(s)")
        for client in filtered:
            sites = website_map.get(client["id"], [])
            with st.container(border=True):
                left, right = st.columns([4, 1])
                left.markdown(f"**{client['name']}**")
                left.caption(f"{client.get('company_name') or 'Company not specified'} · {client.get('email') or 'No email'}")
                left.write("  \n".join([s["url"] for s in sites]) if sites else "No websites added yet.")
                with right:
                    if st.button("＋ Website", key=f"site_{client['id']}"):
                        st.session_state["add_site_for"] = client["id"]
                if st.session_state.get("add_site_for") == client["id"]:
                    with st.form(f"site_form_{client['id']}"):
                        site_url = st.text_input("Website URL", placeholder="https://example.com")
                        label = st.text_input("Label", value="Website")
                        add = st.form_submit_button("Add website")
                    if add:
                        if not site_url.strip().startswith(("http://", "https://")):
                            st.warning("Enter a full URL beginning with http:// or https://.")
                        else:
                            try:
                                db.table("websites").insert({"client_id": client["id"], "url": site_url.strip(), "label": label.strip()}).execute()
                                st.session_state.pop("add_site_for", None)
                                st.rerun()
                            except Exception as exc:
                                st.error(f"Could not add website: {exc}")
    except Exception as exc:
        st.error(f"Could not load clients: {exc}")

elif page == "Website Analyzer":
    st.title("Website analyzer")
    st.caption("Run the original multi-page Gemini analysis and save it to a client record.")
    try:
        clients = fetch_clients()
        websites = fetch_websites()
    except Exception as exc:
        st.error(f"Could not load client websites: {exc}")
        st.stop()

    if not clients:
        st.info("Add a client first, then add the website you want to analyze.")
        st.stop()

    client_labels = {f"{c['name']} · {c.get('company_name') or 'No company'}": c for c in clients}
    selected_label = st.selectbox("Client", list(client_labels.keys()))
    selected_client = client_labels[selected_label]
    client_sites = [w for w in websites if w.get("client_id") == selected_client["id"]]
    site_labels = {f"{w.get('label') or 'Website'} — {w['url']}": w for w in client_sites}
    if site_labels:
        chosen_site_label = st.selectbox("Client website", list(site_labels.keys()))
        selected_site = site_labels[chosen_site_label]
        default_url = selected_site["url"]
    else:
        selected_site = None
        st.warning("This client has no saved website yet. Enter a URL below; it will be saved as a new website.")
        default_url = "https://"

    website_url = st.text_input("Website URL to analyze", value=default_url)
    max_pages = st.slider("Maximum pages to inspect", min_value=1, max_value=5, value=5)
    if st.button("🚀 Analyze website", type="primary", use_container_width=True):
        if not GEMINI_API_KEY:
            st.error("GEMINI_API_KEY is missing from your environment or Streamlit Secrets.")
        elif not website_url.strip():
            st.warning("Enter a website URL first.")
        else:
            try:
                from google import genai
                import analyzer_core as analyzer
                analyzer.MODEL = GEMINI_MODEL
                analyzer.client = genai.Client(api_key=GEMINI_API_KEY)
                with st.spinner("Crawling pages and generating the Gemini report…"):
                    pages = analyzer.crawl_website(website_url.strip(), max_pages=max_pages)
                    if not pages:
                        raise ValueError("No readable HTML pages were found on this website.")
                    homepage = pages[0]
                    seo = analyzer.analyze_seo(homepage)
                    contacts = analyzer.extract_contacts(pages)
                    technologies = analyzer.detect_technology(homepage)
                    report = analyzer.analyze_with_gemini(pages, contacts, technologies)

                # Persist a website row when the URL was entered manually.
                if not selected_site or selected_site.get("url", "").rstrip("/") != website_url.strip().rstrip("/"):
                    site_result = db.table("websites").insert({
                        "client_id": selected_client["id"],
                        "url": website_url.strip(),
                        "label": "Analyzed website"
                    }).execute().data
                    website_id = site_result[0]["id"] if site_result else None
                else:
                    website_id = selected_site["id"]

                passed = sum(1 for item in seo.get("checks", []) if item.get("Status") == "Pass")
                total = len(seo.get("checks", []))
                seo_score = round((passed / total) * 100) if total else 0
                audit_row = {
                    "website_id": website_id,
                    "status": "completed",
                    "seo_score": seo_score,
                    "report": report,
                    "seo": seo,
                    "contacts": contacts,
                    "technologies": technologies,
                    "pages": [{"url": p.get("url"), "title": p.get("title"), "description": p.get("description")} for p in pages]
                }
                db.table("audits").insert(audit_row).execute()
                st.session_state["wia_latest_audit"] = {
                    "report": report, "seo": seo, "contacts": contacts,
                    "technologies": technologies, "pages": pages,
                    "seo_score": seo_score, "client_name": selected_client["name"],
                    "website_url": website_url.strip()
                }
                st.success("Analysis completed and saved to this client's audit history.")
            except Exception as exc:
                st.error(f"Analysis failed: {exc}")

    result = st.session_state.get("wia_latest_audit")
    if result:
        st.divider()
        st.subheader(result["report"].get("company_name") or "Website intelligence report")
        st.caption(f"Client: {result['client_name']} · Website: {result['website_url']}")
        m1, m2, m3 = st.columns(3)
        m1.metric("SEO checklist score", f"{result['seo_score']}%")
        m2.metric("Pages analyzed", len(result["pages"]))
        m3.metric("Public emails found", len(result["contacts"].get("emails", [])))
        tabs = st.tabs(["Business intelligence", "SEO audit", "Contacts & technology", "Downloads"])
        with tabs[0]:
            rep = result["report"]
            for key, label in [("business_overview", "Business overview"), ("industry", "Industry"), ("website_type", "Website type"), ("business_model", "Business model")]:
                if rep.get(key):
                    st.markdown(f"**{label}**")
                    st.write(rep[key])
            for key, label in [("products_services", "Products and services"), ("target_audience", "Target audience"), ("strengths", "Strengths"), ("weaknesses", "Potential weaknesses"), ("opportunities", "Opportunities"), ("competitor_search_terms", "Suggested competitor search terms")]:
                if rep.get(key):
                    st.markdown(f"**{label}**")
                    st.write(rep[key])
            st.caption("Competitor search terms are AI-generated suggestions, not verified competitor findings.")
        with tabs[1]:
            st.dataframe(result["seo"].get("checks", []), use_container_width=True, hide_index=True)
        with tabs[2]:
            st.write("**Emails**", result["contacts"].get("emails", []))
            st.write("**Phones**", result["contacts"].get("phones", []))
            st.write("**Social profiles**", result["contacts"].get("social_links", []))
            st.write("**Detected technologies**", result["technologies"])
        with tabs[3]:
            import pandas as pd
            from io import BytesIO
            json_payload = json.dumps({"business": result["report"], "seo": result["seo"], "contacts": result["contacts"], "technologies": result["technologies"], "pages": [{"url": p.get("url"), "title": p.get("title"), "description": p.get("description")} for p in result["pages"]]}, indent=2, ensure_ascii=False)
            st.download_button("Download JSON", json_payload, file_name="website_intelligence_report.json", mime="application/json")
            try:
                import analyzer_core as analyzer
                excel = analyzer.create_excel_report(result["report"], result["seo"], result["contacts"], result["technologies"], result["pages"])
                pdf = analyzer.create_pdf_report(result["report"], result["seo"], result["contacts"], result["technologies"])
                c1, c2 = st.columns(2)
                c1.download_button("Download Excel", excel, file_name="website_intelligence_report.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                c2.download_button("Download PDF", pdf, file_name="website_intelligence_report.pdf", mime="application/pdf")
                profile = fetch_profile()
                branded = branded_pdf(result, profile.get("agency_name") or "Website Intelligence", profile.get("report_footer") or "Confidential client report", profile.get("brand_color") or "#3157D5")
                st.download_button("Download white-label PDF", branded, file_name="branded_website_audit.pdf", mime="application/pdf")
            except Exception as exc:
                st.warning(f"PDF/Excel export could not be prepared: {exc}")


elif page == "Audit History":
    st.title("Audit history")
    st.caption("Review previous website analyses saved in your agency workspace.")
    try:
        rows = db.table("audits").select("id, website_id, status, seo_score, report, seo, contacts, technologies, pages, created_at").order("created_at", desc=True).limit(100).execute().data
        websites = fetch_websites()
        clients = fetch_clients()
        site_map = {w["id"]: w for w in websites}
        client_map = {c["id"]: c for c in clients}
        if not rows:
            st.info("No saved audits yet. Run an analysis from Website Analyzer to create your first audit.")
        else:
            display = []
            for a in rows:
                site = site_map.get(a.get("website_id"), {})
                client = client_map.get(site.get("client_id"), {})
                display.append({"Date": (a.get("created_at") or "")[:19].replace("T", " "), "Client": client.get("name", "—"), "Website": site.get("url", "—"), "SEO score": f"{a.get('seo_score', 0)}%", "Status": a.get("status", "completed")})
            st.dataframe(display, use_container_width=True, hide_index=True)
            choices = {f"{(a.get('created_at') or '')[:19]} · {site_map.get(a.get('website_id'), {}).get('url', 'Website')} · {a.get('seo_score', 0)}%": a for a in rows}
            selected = st.selectbox("Open an audit", list(choices.keys()))
            audit = choices[selected]
            site = site_map.get(audit.get("website_id"), {})
            client = client_map.get(site.get("client_id"), {})
            payload = {"report": audit.get("report") or {}, "seo": audit.get("seo") or {}, "contacts": audit.get("contacts") or {}, "technologies": audit.get("technologies") or [], "pages": audit.get("pages") or [], "seo_score": audit.get("seo_score", 0), "client_name": client.get("name", "—"), "website_url": site.get("url", "—"), "created_at": audit.get("created_at", "")}
            st.subheader(payload["report"].get("company_name") or "Saved website report")
            st.caption(f"{payload['client_name']} · {payload['website_url']} · {payload['created_at']}")
            st.metric("SEO checklist score", f"{payload['seo_score']}%")
            with st.expander("Business intelligence", expanded=True):
                for key in ["business_overview", "industry", "website_type", "business_model", "products_services", "target_audience", "strengths", "weaknesses", "opportunities"]:
                    if payload["report"].get(key):
                        st.markdown(f"**{key.replace('_', ' ').title()}**")
                        st.write(payload["report"][key])
            with st.expander("SEO checks"):
                st.dataframe(payload["seo"].get("checks", []), use_container_width=True, hide_index=True)
            with st.expander("Contacts and technologies"):
                st.write("Emails", payload["contacts"].get("emails", []))
                st.write("Phones", payload["contacts"].get("phones", []))
                st.write("Social profiles", payload["contacts"].get("social_links", []))
                st.write("Technologies", payload["technologies"])
            profile = fetch_profile()
            pdf_bytes = branded_pdf(payload, profile.get("agency_name") or "Website Intelligence", profile.get("report_footer") or "Confidential client report", profile.get("brand_color") or "#3157D5")
            st.download_button("Download branded PDF", pdf_bytes, file_name="website_audit_report.pdf", mime="application/pdf")
    except Exception as exc:
        st.error(f"Could not load audit history: {exc}")

elif page == "Settings":
    st.title("Workspace settings")
    st.caption("Set the agency identity used on client-facing reports.")
    try:
        profile = fetch_profile()
        with st.form("agency_branding_form"):
            agency_name = st.text_input("Agency name", value=profile.get("agency_name") or "")
            report_footer = st.text_input("Report footer text", value=profile.get("report_footer") or "Confidential client report")
            brand_color = st.text_input("Brand accent color (hex)", value=profile.get("brand_color") or "#3157D5", help="Example: #3157D5")
            save_brand = st.form_submit_button("Save branding", use_container_width=True)
        if save_brand:
            import re
            if not re.fullmatch(r"#[0-9A-Fa-f]{6}", brand_color.strip()):
                st.error("Enter a valid six-digit hex color, such as #3157D5.")
            else:
                db.table("profiles").upsert({"id": user.id, "agency_name": agency_name.strip(), "report_footer": report_footer.strip(), "brand_color": brand_color.strip()}, on_conflict="id").execute()
                st.success("Agency branding saved.")
                st.rerun()
        st.subheader("Report branding preview")
        st.markdown(f"<div style='border-left:6px solid {profile.get('brand_color') or '#3157D5'};padding:12px 16px;background:#131e33;border-radius:8px'><strong>{profile.get('agency_name') or 'Your agency name'}</strong><br/><span style='color:#9ba9c2'>{profile.get('report_footer') or 'Confidential client report'}</span></div>", unsafe_allow_html=True)
    except Exception as exc:
        st.error(f"Could not load or save agency settings: {exc}")
    st.subheader("Connected services")
    st.write("Supabase database: configured")
    st.write("Gemini API:", "configured" if GEMINI_API_KEY else "not configured")
