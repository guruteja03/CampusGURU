import base64
import hashlib
import io
import streamlit as st

from src.auth import require_auth, logout_user
from src.pdf_processor import extract_text_from_pdf
from src.text_chunker import create_chunks
from src.embeddings import load_embedding_model, generate_embeddings
from src.gemini import generate_answer
from src.database import (
    get_supabase_client,
    insert_document_chunks,
    prepare_document_records,
    search_similar_chunks,
    get_all_documents,
    create_chat_session,
    get_user_chat_sessions,
    get_session_messages,
    save_chat_message,
    delete_chat_session,
)

# --------------------------------
# 1. Page Configuration & Theme CSS
# --------------------------------
st.set_page_config(
    page_title="CampusGURU",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


def get_base64_image(image_path: str) -> str:
    try:
        from PIL import Image

        img = Image.open(image_path).convert("RGBA")
        pixels = img.getdata()
        new_pixels = []
        for r, g, b, a in pixels:
            # Make white / near-white background pixels transparent
            if r > 240 and g > 240 and b > 240:
                new_pixels.append((255, 255, 255, 0))
            else:
                new_pixels.append((r, g, b, a))
        img.putdata(new_pixels)
        buffer = io.BytesIO()
        img.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")
    except ImportError:
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode("utf-8")

robo_base64 = get_base64_image("images.png")

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Roboto:wght@400;500;700&display=swap');

        /* Global Roboto Font & ZAY-G Pastel Lavender-Blue Gradient */
        html, body, [class*="css"] {
            font-family: 'Roboto', sans-serif !important;
        }

        .stApp {
            background: linear-gradient(135deg, #EEF2FF 0%, #E0E7FF 45%, #F3E8FF 100%);
            color: #0f172a;
        }

        /* Glassmorphic Sidebar */
        [data-testid="stSidebar"] {
            background-color: rgba(255, 255, 255, 0.78) !important;
            backdrop-filter: blur(12px);
            border-right: 1px solid rgba(255, 255, 255, 0.7);
        }

        /* Large CampusGURU Title in Sidebar */
        [data-testid="stSidebar"] h3 {
            font-size: 1.9rem !important;
            font-weight: 700 !important;
            color: #1E1B4B !important;
            letter-spacing: 0.4px;
            margin-bottom: 0.2rem !important;
        }

        /* Pill-Shaped Sidebar Buttons */
        [data-testid="stSidebar"] .stButton > button {
            border-radius: 999px !important;
            background-color: #E8ECF8 !important;
            color: #1E293B !important;
            border: none !important;
            font-weight: 500 !important;
            padding: 0.55rem 1.2rem !important;
            transition: all 0.2s ease;
        }

        [data-testid="stSidebar"] .stButton > button:hover {
            background-color: #DCE2F7 !important;
            transform: translateX(3px);
        }

        /* Compact Top Hero Banner */
        .cg-hero {
            background: rgba(255, 255, 255, 0.72);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.8);
            border-radius: 22px;
            padding: 18px 24px;
            margin-bottom: 16px;
            box-shadow: 0 8px 24px rgba(79, 70, 229, 0.06);
        }

        /* Centered Robot Mascot Welcome Area in Chat Tab (Transparent, No Box) */
        .cg-welcome-card {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            text-align: center;
            background: transparent !important;
            border: none !important;
            box-shadow: none !important;
            padding: 18px 16px 12px 16px;
        }

        .cg-welcome-card img {
            width: 155px;
            height: 155px;
            object-fit: contain;
            background: transparent !important;
            border: none !important;
            border-radius: 0 !important;
            box-shadow: none !important;
            mix-blend-mode: multiply;
            margin-bottom: 12px;
        }

        .cg-welcome-card p {
            font-size: 1.5rem !important;
            font-weight: 500 !important;
            color: #111827 !important;
            margin-top: 4px !important;
        }

        /* Standard Cards (Upload, Manage & Auth Forms) */
        .cg-card, [data-testid="stForm"] {
            background: rgba(255, 255, 255, 0.88) !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 18px !important;
            padding: 18px 20px !important;
            margin-bottom: 12px;
            box-shadow: 0 4px 14px rgba(30, 58, 138, 0.04) !important;
        }

        .cg-badge {
            display: inline-block;
            background: #E0E7FF;
            color: #4338CA;
            font-size: 12px;
            font-weight: 600;
            padding: 4px 12px;
            border-radius: 999px;
            margin-bottom: 6px;
        }

        /* Auth Form Inputs & Buttons */
        .stTextInput > div > div > input {
            border-radius: 12px !important;
            border: 1px solid #CBD5E1 !important;
            background-color: #F8FAFC !important;
        }

        .stTextInput > div > div > input:focus {
            border-color: #4355F9 !important;
            background-color: #FFFFFF !important;
        }

        .stButton > button {
            border-radius: 12px !important;
            font-weight: 600 !important;
            transition: all 0.2s ease !important;
        }

        /* Curved Box Navigation Tabs with ZAY-G Royal Blue Active State */
        .stTabs [data-baseweb="tab-list"] {
            gap: 10px !important;
            background-color: transparent !important;
            border-bottom: none !important;
            margin-bottom: 10px !important;
            padding: 4px 0 !important;
        }

        .stTabs button[data-baseweb="tab"] {
            border-radius: 14px !important;
            overflow: hidden !important;
            background-color: rgba(255, 255, 255, 0.88) !important;
            border: 1px solid #E2E8F0 !important;
            color: #334155 !important;
            padding: 8px 20px !important;
            font-weight: 500 !important;
            transition: all 0.2s ease !important;
            box-shadow: 0 2px 6px rgba(0, 0, 0, 0.04) !important;
        }

        .stTabs button[data-baseweb="tab"]:hover {
            border-color: #4355F9 !important;
            color: #4355F9 !important;
        }

        /* Selected Tab - Curved Royal Blue Box */
        .stTabs button[data-baseweb="tab"][aria-selected="true"] {
            background-color: #4355F9 !important;
            color: #FFFFFF !important;
            border: 1px solid #4355F9 !important;
            border-radius: 14px !important;
            font-weight: 600 !important;
            box-shadow: 0 4px 14px rgba(67, 85, 249, 0.30) !important;
        }

        .stTabs button[data-baseweb="tab"][aria-selected="true"] p,
        .stTabs button[data-baseweb="tab"][aria-selected="true"] span,
        .stTabs button[data-baseweb="tab"][aria-selected="true"] div {
            color: #FFFFFF !important;
        }

        /* Remove Streamlit's Red Active Indicator & Gray Bottom Divider */
        .stTabs [data-baseweb="tab-highlight"],
        .stTabs [data-baseweb="tab-border"] {
            display: none !important;
            height: 0 !important;
            background: transparent !important;
        }

        /* Chat Message Bubbles */
        [data-testid="stChatMessage"] {
            border-radius: 18px !important;
            padding: 12px 16px !important;
            border: none !important;
            box-shadow: 0 3px 12px rgba(0, 0, 0, 0.04);
            margin-bottom: 10px !important;
        }

        /* User Bubble - Vibrant Royal Blue */
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
            background-color: #4355F9 !important;
            color: #FFFFFF !important;
        }

        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) p {
            color: #FFFFFF !important;
        }

        /* Assistant Bubble - Clean White Card */
        [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
            background-color: #FFFFFF !important;
            color: #1F2937 !important;
        }

        /* Fixed Bottom Chat Input Bar (ChatGPT Style) */
        [data-testid="stChatInput"] {
            position: fixed !important;
            bottom: 20px !important;
            left: calc(21rem + 3rem) !important;
            right: 3rem !important;
            width: auto !important;
            z-index: 999 !important;
            border-radius: 999px !important;
            background-color: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            box-shadow: 0 4px 20px rgba(67, 85, 249, 0.14) !important;
        }

        /* Adjust Chat Input position when Sidebar is collapsed */
        section[data-testid="stSidebar"][aria-expanded="false"] ~ div [data-testid="stChatInput"] {
            left: 3rem !important;
        }

        /* Prevent bottom chat messages from being hidden behind the fixed input bar */
        .main .block-container {
            padding-bottom: 110px !important;
        }

        @media (max-width: 768px) {
            .cg-hero, .cg-card, [data-testid="stForm"] {
                padding: 14px 16px !important;
                border-radius: 14px !important;
            }
            [data-testid="stChatInput"] {
                left: 1rem !important;
                right: 1rem !important;
                bottom: 14px !important;
            }
        }
    </style>
    """,
    unsafe_allow_html=True,
)

# --------------------------------
# 2. Session State, DB & Gatekeeper
# --------------------------------
if "messages" not in st.session_state:
    st.session_state.messages = []

if "current_session_id" not in st.session_state:
    st.session_state.current_session_id = None

supabase = get_supabase_client()

# Gatekeeper: blocks app below this line until user logs in
current_user = require_auth(supabase)
user_id = current_user.id


@st.cache_resource
def get_model():
    return load_embedding_model()


# Load documents once for sidebar & manage tab (scoped to logged-in user)
try:
    documents = get_all_documents(supabase, user_id=user_id)
    db_error = None
except Exception as error:
    documents = []
    db_error = error

# --------------------------------
# 3. Sidebar (Profile, Status & Quick Actions)
# --------------------------------
with st.sidebar:
    st.markdown("### 🎓 CampusGURU")
    st.caption("AI-Powered College Knowledge Assistant")

    st.markdown(
        f"""
        <div class="cg-card" style="padding: 12px 14px; margin-top: 10px;">
            <span class="cg-badge">Signed In</span>
            <p style="margin:0; font-weight:600; font-size:13px; color:#1E1B4B; word-break:break-all;">
                {current_user.email}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()

    if db_error is None:
        st.success("● Supabase Connected")
    else:
        st.error("● Database Connection Issue")

    st.metric("Indexed PDFs", len(documents))
    st.metric("Chat Messages", len(st.session_state.messages))

    st.divider()
    st.markdown("**💬 Chat History**")

    if st.button("➕ New Chat", use_container_width=True):
        st.session_state.current_session_id = None
        st.session_state.messages = []
        st.rerun()

    try:
        chat_sessions = get_user_chat_sessions(supabase, user_id)
    except Exception:
        chat_sessions = []

    if chat_sessions:
        for chat in chat_sessions:
            col_open, col_del = st.columns([4, 1])
            with col_open:
                label = chat["title"] if len(chat["title"]) <= 24 else f"{chat['title'][:24]}..."
                if st.button(label, key=f"open_chat_{chat['id']}", use_container_width=True):
                    st.session_state.current_session_id = chat["id"]
                    st.session_state.messages = get_session_messages(supabase, chat["id"])
                    st.rerun()
            with col_del:
                if st.button("🗑️", key=f"del_chat_{chat['id']}", use_container_width=True):
                    delete_chat_session(supabase, chat["id"], user_id)
                    if st.session_state.current_session_id == chat["id"]:
                        st.session_state.current_session_id = None
                        st.session_state.messages = []
                    st.rerun()
    else:
        st.caption("No saved chats yet.")

    st.divider()
    if st.button("🗑️ Clear Current Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.current_session_id = None
        st.rerun()

    if st.button("🚪 Logout", use_container_width=True):
        logout_user(supabase)

# --------------------------------
# 4. Header Card
# --------------------------------
st.markdown(
    """
    <div class="cg-hero">
        <span class="cg-badge">RAG + Gemini Assistant</span>
        <h2 style="margin:0; color:#1e1b4b;">🎓 CampusGURU</h2>
        <p style="margin:4px 0 0 0; color:#334155;">
            Upload college PDFs, manage your knowledge base, and ask questions with verified source citations.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# --------------------------------
# 5. Main Navigation Tabs (Mobile & Desktop Friendly)
# --------------------------------
tab_chat, tab_upload, tab_manage = st.tabs(
    ["💬 Ask CampusGURU", "📄 Upload PDFs", f"📁 Manage Documents ({len(documents)})"]
)

# ================================
# TAB 1: Chat Interface
# ================================
with tab_chat:
    if not st.session_state.messages:
        st.markdown(
            f"""
            <div class="cg-welcome-card">
                <img src="data:image/png;base64,{robo_base64}" alt="CampusGURU Robot" />
                <span class="cg-badge">Ready to help</span>
                <p style="margin:0;">
                    Ask anything from your uploaded documents.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message["role"] == "assistant":
                sources = message.get("sources", [])
                if sources:
                    with st.expander(f"📚 View Sources ({len(sources)})"):
                        for index, source in enumerate(sources):
                            st.markdown(
                                f"**Source {index + 1}: {source['document_name']} "
                                f"(Page {source['page_number']})** · "
                                f"`Similarity: {round(source['similarity'], 4)}`"
                            )
                            st.write(source["content"])
                            if index < len(sources) - 1:
                                st.divider()

    prompt = st.chat_input("Ask a question about your college documents...")

    if prompt:
        if st.session_state.current_session_id is None:
            st.session_state.current_session_id = create_chat_session(
                supabase, user_id, prompt
            )

        session_id = st.session_state.current_session_id
        save_chat_message(supabase, session_id, user_id, "user", prompt)
        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.chat_message("user"):
            st.markdown(prompt)

        try:
            with st.chat_message("assistant"):
                with st.spinner("Searching your documents..."):
                    previous_messages = st.session_state.messages[:-1][-4:]
                    conversation_history = ""
                    for message in previous_messages:
                        role = message["role"].capitalize()
                        conversation_history += f"{role}: {message['content']}\n"

                    retrieval_query = conversation_history + f"\nCurrent question: {prompt}"

                    model = get_model()
                    question_embedding = model.encode(
                        retrieval_query,
                        convert_to_numpy=True,
                        normalize_embeddings=True,
                    )

                    results = search_similar_chunks(
                        supabase,
                        question_embedding,
                        user_id=user_id,
                        match_count=5,
                    )

                    SIMILARITY_THRESHOLD = 0.10
                    results = [
                        result
                        for result in results
                        if result["similarity"] >= SIMILARITY_THRESHOLD
                    ]

                if not results:
                    answer = "No relevant content found in your uploaded documents."
                    sources = []
                    st.warning(answer)
                else:
                    context_parts = []
                    for index, result in enumerate(results):
                        context_parts.append(
                            f"""
Source {index + 1}:
Document: {result['document_name']}
Page: {result['page_number']}
Content: {result['content']}
"""
                        )

                    context = "\n".join(context_parts)
                    gemini_question = f"""
Previous conversation:
{conversation_history}

Current question:
{prompt}
"""

                    with st.spinner("GURU is generating your answer..."):
                        answer = generate_answer(gemini_question, context)

                    sources = [
                        {
                            "document_name": result["document_name"],
                            "page_number": result["page_number"],
                            "content": result["content"],
                            "similarity": result["similarity"],
                        }
                        for result in results
                    ]

                    st.markdown(answer)

                    with st.expander(f"📚 View Sources ({len(sources)})"):
                        for index, source in enumerate(sources):
                            st.markdown(
                                f"**Source {index + 1}: {source['document_name']} "
                                f"(Page {source['page_number']})** · "
                                f"`Similarity: {round(source['similarity'], 4)}`"
                            )
                            st.write(source["content"])
                            if index < len(sources) - 1:
                                st.divider()

            save_chat_message(supabase, session_id, user_id, "assistant", answer)
            st.session_state.messages.append(
                {"role": "assistant", "content": answer, "sources": sources}
            )
            st.rerun()

        except Exception as error:
            error_message = "Sorry, something went wrong while generating your answer."
            with st.chat_message("assistant"):
                st.error(error_message)
                st.exception(error)

            st.session_state.messages.append(
                {"role": "assistant", "content": error_message, "sources": []}
            )

# ================================
# TAB 2: Upload Documents
# ================================
with tab_upload:
    st.markdown(
        """
        <div class="cg-card">
            <span class="cg-badge">Step 1 · Knowledge Ingestion</span>
            <h4 style="margin:0 0 4px 0;">Upload College Documents</h4>
            <p style="margin:0; color:#475569; font-size:14px;">
                Select one or more PDF files to extract text, generate 384-d embeddings, and store in Supabase.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    uploaded_files = st.file_uploader(
        "Choose PDF files",
        type=["pdf"],
        accept_multiple_files=True,
    )

    if uploaded_files:
        st.info(f"{len(uploaded_files)} PDF file(s) selected.")

        if st.button("🚀 Process All PDFs", type="primary"):
            model = get_model()
            processed_count = 0
            failed_count = 0
            seen_document_ids = set()

            for uploaded_file in uploaded_files:
                with st.container():
                    st.subheader(f"Processing: {uploaded_file.name}")

                    try:
                        pdf_bytes = uploaded_file.getvalue()
                        document_id = hashlib.sha256(pdf_bytes).hexdigest()

                        if document_id in seen_document_ids:
                            st.warning(f"Duplicate file skipped: {uploaded_file.name}")
                            continue

                        seen_document_ids.add(document_id)
                        pages = extract_text_from_pdf(pdf_bytes)

                        if not pages:
                            st.warning(f"No readable text found in {uploaded_file.name}.")
                            failed_count += 1
                            continue

                        chunks = create_chunks(pages)
                        if not chunks:
                            st.warning(f"No text chunks generated for {uploaded_file.name}.")
                            failed_count += 1
                            continue

                        embeddings = generate_embeddings(chunks, model)
                        if len(embeddings) != len(chunks) or embeddings.shape[1] != 384:
                            st.error("Embedding validation failed.")
                            failed_count += 1
                            continue

                        records = prepare_document_records(
                            chunks,
                            embeddings,
                            document_id,
                            uploaded_file.name,
                        )

                        # Tag each chunk with the authenticated user's ID
                        for record in records:
                            record["user_id"] = user_id

                        with st.spinner(f"Saving {uploaded_file.name}..."):
                            supabase.table("document_chunks").delete().eq(
                                "document_id", document_id
                            ).eq("user_id", user_id).execute()
                            response = insert_document_chunks(supabase, records)

                        st.success(f"{uploaded_file.name} stored successfully!")
                        c1, c2, c3 = st.columns(3)
                        c1.metric("Pages", len(pages))
                        c2.metric("Chunks", len(chunks))
                        c3.metric("Stored Records", len(response.data or []))

                        processed_count += 1

                    except Exception as error:
                        st.error(f"Failed to process {uploaded_file.name}")
                        st.exception(error)
                        failed_count += 1

            st.divider()
            st.success(f"Successfully processed: {processed_count}")
            if failed_count:
                st.warning(f"Failed documents: {failed_count}")

# ================================
# TAB 3: Manage Documents
# ================================
with tab_manage:
    if db_error is not None:
        st.error("Could not load documents.")
        st.exception(db_error)
    elif documents:
        st.write(f"Total uploaded documents: **{len(documents)}**")

        for document in documents:
            st.markdown(
                f"""
                <div class="cg-card">
                    <span class="cg-badge">Indexed PDF</span>
                    <h4 style="margin:0 0 4px 0;">📄 {document['document_name']}</h4>
                    <p style="margin:0; color:#475569; font-size:13px;">
                        Chunks: <b>{document['chunk_count']}</b> · Uploaded: {document['uploaded_at']}
                    </p>
                </div>
                """,
                unsafe_allow_html=True,
            )

            if st.button(
                f"🗑️ Delete {document['document_name']}",
                key=f"delete_{document['document_id']}",
            ):
                supabase.table("document_chunks").delete().eq(
                    "document_id", document["document_id"]
                ).eq("user_id", user_id).execute()
                st.success("Document deleted successfully!")
                st.rerun()
    else:
        st.info("No documents uploaded yet. Go to the 'Upload PDFs' tab to add files.")