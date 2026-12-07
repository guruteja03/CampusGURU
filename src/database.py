import streamlit as st
import extra_streamlit_components as stx
from supabase import create_client, ClientOptions
from supabase.lib.client_options import SyncSupportedStorage


class SessionAuthStorage(SyncSupportedStorage):

    def __init__(self):
        self.cookie_manager = stx.CookieManager(
            key="campusguru_auth_cookies"
        )

    def get_item(self, key: str):
        return self.cookie_manager.get(key)

    def set_item(self, key: str, value: str) -> None:
        self.cookie_manager.set(
            key,
            value,
            key=f"campusguru_set_{key}",
            path="/",
            max_age=60 * 60 * 24 * 30,
            same_site="lax",
            secure=True
        )

    def remove_item(self, key: str) -> None:
        self.cookie_manager.set(
            key,
            "",
            key=f"campusguru_remove_{key}",
            path="/",
            max_age=0
        )


def get_supabase_client():
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_SECRET_KEY"]

    options = ClientOptions(
        storage=SessionAuthStorage(),
        auto_refresh_token=True,
        persist_session=True
    )

    return create_client(url, key, options=options)


def insert_document_chunks(supabase, records):
    response = (
        supabase
        .table("document_chunks")
        .insert(records)
        .execute()
    )

    return response


def prepare_document_records(chunks, embeddings, document_id, document_name, user_id=None):
    records = []

    for chunk, embedding in zip(chunks, embeddings):
        record = {
            "document_id": document_id,
            "document_name": document_name,
            "page_number": chunk["page"],
            "content": chunk["text"],
            "embedding": embedding.tolist(),
            "metadata": {}
        }
        if user_id is not None:
            record["user_id"] = user_id
        records.append(record)

    return records


def search_similar_chunks(supabase, query_embedding, user_id=None, match_count=5):
    # Uses your existing match_document_chunks RPC without altering its SQL definition
    response = supabase.rpc(
        "match_document_chunks",
        {
            "query_embedding": query_embedding.tolist(),
            "match_count": match_count * 4
        }
    ).execute()

    results = response.data or []
    if user_id is None or not results:
        return results[:match_count]

    chunk_ids = [r["id"] for r in results]
    owned_rows = (
        supabase
        .table("document_chunks")
        .select("id")
        .eq("user_id", user_id)
        .in_("id", chunk_ids)
        .execute()
        .data or []
    )
    owned_ids = {row["id"] for row in owned_rows}

    return [r for r in results if r["id"] in owned_ids][:match_count]


def get_all_documents(supabase, user_id=None):
    if user_id is None:
        response = (
            supabase
            .table("document_summary")
            .select("*")
            .order("uploaded_at", desc=True)
            .execute()
        )
        return response.data

    # Groups directly from document_chunks so document_summary schema stays untouched
    rows = (
        supabase
        .table("document_chunks")
        .select("document_id, document_name, created_at")
        .eq("user_id", user_id)
        .order("created_at", desc=True)
        .execute()
        .data or []
    )

    docs = {}
    for row in rows:
        doc_id = row["document_id"]
        if doc_id not in docs:
            docs[doc_id] = {
                "document_id": doc_id,
                "document_name": row["document_name"],
                "chunk_count": 0,
                "uploaded_at": row.get("created_at", ""),
            }
        docs[doc_id]["chunk_count"] += 1

    return list(docs.values())


def create_chat_session(supabase, user_id: str, title: str = "New Chat") -> str:
    res = (
        supabase
        .table("chat_sessions")
        .insert({"user_id": user_id, "title": title[:60]})
        .execute()
    )
    return res.data[0]["id"]


def get_user_chat_sessions(supabase, user_id: str):
    res = (
        supabase
        .table("chat_sessions")
        .select("id, title, updated_at")
        .eq("user_id", user_id)
        .order("updated_at", desc=True)
        .execute()
    )
    return res.data or []


def get_session_messages(supabase, session_id: str):
    res = (
        supabase
        .table("chat_messages")
        .select("role, content")
        .eq("session_id", session_id)
        .order("created_at", desc=False)
        .execute()
    )
    return res.data or []


def save_chat_message(supabase, session_id: str, user_id: str, role: str, content: str):
    supabase.table("chat_messages").insert({
        "session_id": session_id,
        "user_id": user_id,
        "role": role,
        "content": content,
    }).execute()
    supabase.table("chat_sessions").update({"updated_at": "now()"}).eq("id", session_id).execute()


def delete_chat_session(supabase, session_id: str, user_id: str):
    supabase.table("chat_sessions").delete().eq("id", session_id).eq("user_id", user_id).execute()