import os
import traceback
from datetime import date
from pathlib import Path

import streamlit as st

from src.database.analytics_repository import (
    get_analytics_stats,
    save_query_analytics
)
from src.database.chat_repository import clear_chat, load_chat, save_chat
from src.database.document_repository import (
    delete_document,
    get_documents_by_user,
    save_document
)
from src.database.error_repository import log_error
from src.database.feedback_repository import save_feedback
from src.database.user_repository import (
    create_user,
    get_user_by_username,
    verify_user_credentials
)
from src.ingestion.add_pdf import add_pdf
from src.pipeline.rag_pipeline import ask_question, reload

EXAMPLES = [
    "What is metformin?",
    "How do SGLT2 inhibitors protect the heart and kidneys?",
    "What are the side effects of GLP-1 receptor agonists?"
]

st.set_page_config(
    page_title="Medical Literature Assistant",
    page_icon="🩺",
    layout="centered"
)

# =========================
# Login
# =========================

def log_in(user):
    st.session_state.user_id = user.id
    st.session_state.username = user.username
    st.session_state.messages = load_chat(user.id)
    st.rerun()


def show_login_page():

    _, card, _ = st.columns([1, 4, 1])

    with card:
        st.header("🩺 Medical Literature Assistant")
        st.write("Ask questions about medical papers and see the page each answer came from.")

        with st.container(border=True):
            login_tab, signup_tab = st.tabs(["Log in", "Sign up"])

            with login_tab, st.form("login", border=False):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")

                if st.form_submit_button("Log in", type="primary", width="stretch"):
                    if not username or not password:
                        st.error("Enter your username and password.")
                    elif verify_user_credentials(username, password):
                        log_in(get_user_by_username(username))
                    else:
                        st.error("Wrong username or password.")

            with signup_tab, st.form("signup", border=False):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                confirm = st.text_input("Confirm password", type="password")

                if st.form_submit_button("Create account", type="primary", width="stretch"):
                    user = None

                    if not username or not password:
                        st.error("Choose a username and password.")
                    elif password != confirm:
                        st.error("The passwords do not match.")
                    else:
                        try:
                            user = create_user(username, password)
                        except ValueError as e:
                            st.error(str(e))
                        except Exception:
                            st.error("Could not create the account. Please try again.")

                    if user:
                        log_in(user)

        st.caption("A student project for exploring research papers. Not medical advice.")


if not st.session_state.get("user_id"):
    show_login_page()
    st.stop()

user_id = st.session_state.user_id
messages = st.session_state.messages

# =========================
# Chat
# =========================

def record_feedback(chat_id, key):
    rating = st.session_state[key]  # 1 is thumbs up, 0 is down, None is cleared
    if rating is None:
        return
    try:
        save_feedback(user_id, chat_id, bool(rating))
        st.toast("Thanks for your feedback!")
    except Exception as e:
        st.toast(f"Could not save your feedback: {e}")


def show_answer(message):

    with st.chat_message("assistant", avatar="🩺"):
        st.markdown(message["answer"])

        if message["sources"]:
            st.caption("Sources")

            with st.container(horizontal=True):
                for source in message["sources"]:
                    page = f"p. {source['page']} · " if source.get("page") else ""

                    with st.popover(f"{page}{Path(source['pdf']).stem}", icon=":material/description:"):
                        st.caption(f"{page}{source['pdf']}")
                        st.text(source.get("text") or source["preview"])

        if message.get("db_id"):
            key = f"feedback_{message['db_id']}"
            st.feedback(
                "thumbs",
                key=key,
                on_change=record_feedback,
                args=(message["db_id"], key)
            )


def answer_question(question):
    """Ask, save and return the message, or None if it failed."""

    try:
        with st.spinner("Searching the papers..."):
            answer, sources, confidence, timing = ask_question(
                question, messages, user_id
            )
    except Exception as e:
        st.error(f"Something went wrong: {e}")
        log_error(user_id, "QueryError", str(e), traceback.format_exc())
        return None

    # Gemini failed or returned nothing
    if not answer:
        answer = "I could not generate an answer. Please try again."
        confidence = 0.0
        timing = {"retrieval_time": 0, "generation_time": 0, "total_time": 0}

    message = {
        "question": question,
        "answer": answer,
        "sources": sources,
        "confidence": confidence
    }
    messages.append(message)

    try:
        message["db_id"] = save_chat(
            user_id, question, answer, sources, confidence
        ).id
    except Exception as e:
        st.error(f"This answer could not be saved: {e}")
        log_error(user_id, "DatabaseError", str(e), traceback.format_exc())
        return message

    try:
        save_query_analytics(
            user_id,
            question,
            confidence=confidence,
            num_sources=len(sources),
            **timing
        )
    except Exception as e:
        print(f"Error saving analytics: {e}")

    return message


def pick_example(example):
    st.session_state.example = example


st.title("Medical Literature Assistant")
st.caption("Answers come only from the papers. Not medical advice.")

question = (
    st.chat_input("Ask about your papers...")
    or st.session_state.pop("example", None)
)

for message in messages:
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(message["question"])
    show_answer(message)

if question:
    with st.chat_message("user", avatar=":material/person:"):
        st.markdown(question)

    message = answer_question(question)
    if message:
        show_answer(message)

elif not messages:
    st.subheader("What would you like to know?")
    for example in EXAMPLES:
        st.button(example, on_click=pick_example, args=(example,), width="stretch")

# =========================
# Sidebar
# =========================

def upload(uploaded_file):

    filename = os.path.basename(uploaded_file.name.replace("\\", "/"))
    save_path = os.path.join("data/uploads", str(user_id), filename)

    try:
        document = save_document(user_id, filename, save_path)
    except ValueError:
        st.info(f"{filename} is already uploaded.")
        return
    except Exception as e:
        st.error(f"Could not save {filename}: {e}")
        return

    try:
        with st.spinner("Reading the PDF..."):
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            with open(save_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
            add_pdf(save_path, user_id)
    except Exception as e:
        delete_document(document.id, user_id)
        st.error(f"Could not add {filename}: {e}")
        log_error(user_id, "UploadError", str(e), traceback.format_exc())
    else:
        reload()
        st.success(f"{filename} is ready to search.")


@st.dialog("Clear chat?")
def confirm_clear():

    st.write("This deletes all your questions and answers.")

    if st.button("Delete my chat", type="primary"):
        try:
            clear_chat(user_id)
        except Exception as e:
            st.error(f"Could not clear the chat: {e}")
        else:
            st.session_state.messages = []
            st.rerun()


def export_text():

    lines = [
        "Medical Literature Assistant - Chat History",
        f"User: {st.session_state.username}",
        f"Export Date: {date.today().isoformat()}",
        ""
    ]

    for message in messages:
        lines += [f"Question: {message['question']}", f"Answer: {message['answer']}", "Sources:"]
        for source in message["sources"]:
            page = f", page {source['page']}" if source.get("page") else ""
            lines.append(f"  - {source['pdf']}{page}")
        lines.append("")

    return "\n".join(lines)


# Drawn after the chat, so the export and stats include the newest answer
with st.sidebar:

    st.subheader(f"Hello, {st.session_state.username}")

    st.markdown("**Your documents**")
    document_list = st.container()

    # The form empties itself on submit, so a deleted PDF is not uploaded again
    with st.form("upload_pdf", clear_on_submit=True):
        uploaded_file = st.file_uploader("Add a PDF", type=["pdf"])
        submitted = st.form_submit_button("Add to my documents", width="stretch")

    if submitted and uploaded_file:
        upload(uploaded_file)

    with document_list:
        documents = get_documents_by_user(user_id)

        if not documents:
            st.caption("None yet. The shared papers are always searched.")

        for doc in documents:
            name, remove = st.columns([5, 1], vertical_alignment="center")
            name.text(doc.filename)

            if remove.button(
                "",
                key=f"delete_{doc.id}",
                icon=":material/close:",
                type="tertiary",
                help=f"Delete {doc.filename}"
            ):
                try:
                    delete_document(doc.id, user_id)
                except Exception as e:
                    st.error(f"Could not delete {doc.filename}: {e}")
                else:
                    st.rerun()

    st.divider()

    st.download_button(
        "Export chat",
        export_text(),
        file_name=f"chat_history_{date.today().isoformat()}.txt",
        icon=":material/download:",
        on_click="ignore",
        disabled=not messages,
        width="stretch"
    )

    if st.button("Clear chat", icon=":material/delete:", disabled=not messages, width="stretch"):
        confirm_clear()

    if st.button("Log out", icon=":material/logout:", width="stretch"):
        st.session_state.clear()
        st.rerun()

    try:
        stats = get_analytics_stats()
        if stats["total_queries"]:
            st.caption(
                f"All users: {stats['total_queries']} questions, "
                f"{stats['avg_total_time']:.1f}s average answer time"
            )
    except Exception as e:
        print(f"Error loading analytics: {e}")
