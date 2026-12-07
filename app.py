import streamlit as st
import json
from core.ai_engine import chat_with_ollama, list_local_models
from core.database import init_db, save_message, get_conversations, get_messages, create_conversation, delete_conversation
from features.prompts import build_system_prompt


def render_copy_button(text, key):
    """Render a native copy button wired to the browser clipboard."""
    safe_text = json.dumps(text).replace("<", "\\u003c")
    widget_key = f"copy_{key}"
    st.button("", icon=":material/content_copy:", key=widget_key, type="tertiary", help="Copy response")
    st.html(f"""
        <script>
        (() => {{
            const wrapper = document.querySelector(".st-key-{widget_key}");
            const button = wrapper && wrapper.querySelector("button");
            if (!button || button.dataset.copyBound) return;
            button.dataset.copyBound = "true";
            const reply = {safe_text};
            button.addEventListener("click", async () => {{
                try {{
                    await navigator.clipboard.writeText(reply);
                    button.style.color = "#a99af8";
                    setTimeout(() => button.style.color = "", 1000);
                }} catch (error) {{
                    const field = document.createElement("textarea");
                    field.value = reply;
                    field.style.position = "fixed";
                    field.style.opacity = "0";
                    document.body.appendChild(field);
                    field.select();
                    document.execCommand("copy");
                    field.remove();
                }}
            }});
        }})();
        </script>
    """, unsafe_allow_javascript=True)


def render_assistant_actions(text, key):
    """Show like/dislike feedback and copy controls below an assistant reply."""
    with st.container(horizontal=True, gap="small", vertical_alignment="center"):
        st.feedback("thumbs", key=f"feedback_{key}", persist_state="session")
        render_copy_button(text, key)

st.set_page_config(page_title="ResearchMate AI", page_icon="ðŸ“š", layout="wide")
init_db()

st.markdown("""
<style>
.block-container {max-width: 1160px; padding-top: 2.25rem; padding-bottom: 7rem;}
[data-testid="stSidebar"] {border-right: 1px solid rgba(255,255,255,.07);}
[data-testid="stAppViewContainer"] {
    isolation: isolate;
    background-image:
        linear-gradient(rgba(10, 11, 13, .82), rgba(10, 11, 13, .87)),
        url("/app/static/researchmate-neon-library.png");
    background-position: center, 50% 38%;
    background-size: cover, 108% auto;
    background-repeat: no-repeat;
    background-attachment: fixed, fixed;
    animation: rm-library-drift 38s ease-in-out infinite alternate;
}
.rm-welcome {margin: clamp(110px, 22vh, 210px) auto 2.5rem; text-align: center; animation: rm-enter .55s ease-out both;}
.rm-kicker {color: #a99af8; font-size: .74rem; font-weight: 650; letter-spacing: .17em; text-transform: uppercase;}
.rm-welcome h1 {margin: .7rem 0 .45rem; font-size: clamp(2rem, 4vw, 2.75rem); letter-spacing: -.04em;}
.rm-welcome p {color: #a6a6b0; font-size: 1.02rem;}
.rm-ideas-label {margin: .25rem 0 .7rem; text-align: center; color: #a6a6b0; font-size: .86rem;}
.rm-sidebar-brand {padding: .2rem 0 .9rem;}
.rm-sidebar-brand strong {font-size: 1.25rem; letter-spacing: -.03em;}
.rm-sidebar-brand span {display: block; margin-top: .2rem; color: #92939b; font-size: .8rem;}
.rm-local-note {margin-top: 1.25rem; padding-top: .9rem; border-top: 1px solid rgba(255,255,255,.08); color: #92939b; font-size: .78rem;}
[data-testid="stChatMessage"] {background: transparent !important;}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) {
    display: flex !important; flex: 1 1 100%; justify-content: flex-end !important; align-items: flex-start;
    width: 100% !important; min-width: 100%; max-width: none; margin: .85rem 0 .3rem 0 !important;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stChatMessageAvatarUser"] {display: none;}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) [data-testid="stChatMessageAvatarAssistant"] {display: none;}
[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stChatMessageContent"] {
    flex: 0 1 auto; width: fit-content; max-width: min(78%, 740px); margin: 0 0 0 auto !important;
    padding: .78rem 1.1rem; border-radius: 22px;
    background: #234f91; color: #f7f8ff;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) {
    display: flex !important; flex: 1 1 100%; justify-content: flex-start !important; align-items: flex-start;
    width: 100% !important; max-width: none; margin: 1.1rem 0 0 !important;
}
[data-testid="stChatMessage"]:has([aria-label="Chat message from assistant"]) [data-testid="stChatMessageContent"] {
    width: auto; max-width: 100%; margin: 0 !important; padding: .25rem 0; background: transparent;
}
@keyframes rm-enter {from {opacity: 0; transform: translateY(8px)} to {opacity: 1; transform: translateY(0)}}
@keyframes rm-library-drift {
    from {background-position: center, 50% 38%; background-size: cover, 108% auto}
    to {background-position: center, 50% 62%; background-size: cover, 114% auto}
}
@keyframes rm-library-drift-mobile {
    from {background-position: center, 50% 44%; background-size: cover, auto 100%}
    to {background-position: center, 50% 56%; background-size: cover, auto 100%}
}
@media (max-width: 700px) {[data-testid="stAppViewContainer"] {background-size: cover, auto 100%; background-position: center, 50% 45%; animation-name: rm-library-drift-mobile}}
@media (max-width: 700px) {[data-testid="stChatMessage"]:has([aria-label="Chat message from user"]) [data-testid="stChatMessageContent"] {max-width: 88%}}
@media (prefers-reduced-motion: reduce) {[data-testid="stAppViewContainer"], .rm-welcome {animation: none !important}}
</style>
""", unsafe_allow_html=True)

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []

def open_conversation(conv_id):
    st.session_state.conversation_id = conv_id
    st.session_state.messages = get_messages(conv_id)


def delete_saved_conversation(conv_id):
    delete_conversation(conv_id)
    if st.session_state.conversation_id == conv_id:
        st.session_state.conversation_id = None
        st.session_state.messages = []


with st.sidebar:
    st.markdown(
        '<div class="rm-sidebar-brand"><strong>ResearchMate</strong>'
        '<span>Your private research studio</span></div>',
        unsafe_allow_html=True,
    )
    if st.button("New research chat", icon=":material/edit_square:", width="stretch", key="new_chat"):
        st.session_state.conversation_id = create_conversation("New conversation")
        st.session_state.messages = []
        st.rerun()

    st.markdown("#### Recent chats")
    conversations = get_conversations()
    with st.container(gap=None):
        for conv_id, title, updated in conversations:
            label = title[:34] + ("…" if len(title) > 34 else "")
            chat_col, delete_col = st.columns([0.80, 0.20], vertical_alignment="center", gap="small")
            with chat_col:
                st.button(
                    label or "Untitled chat",
                    key=f"conv_{conv_id}",
                    icon=":material/chat_bubble_outline:",
                    type="tertiary",
                    width="stretch",
                    wrap=False,
                    on_click=open_conversation,
                    args=(conv_id,),
                )
            with delete_col:
                st.button(
                    "",
                    key=f"delete_conv_{conv_id}",
                    icon=":material/delete_outline:",
                    type="tertiary",
                    help="Delete this chat",
                    on_click=delete_saved_conversation,
                    args=(conv_id,),
                )

    models = list_local_models()
    default_model = "qwen2.5:3b"
    with st.expander("Writing settings", icon=":material/tune:"):
        if models:
            model = st.selectbox("Local model", models, index=models.index(default_model) if default_model in models else 0)
        else:
            model = st.text_input("Model name", value=default_model, help="Example: qwen2.5:3b")
        task = st.selectbox("Writing task", [
            "General academic writing", "Assignment writing", "Research paper section",
            "Abstract writing", "Literature review support", "Grammar correction",
            "Paraphrasing", "Summarization", "Explain a concept"
        ])
        tone = st.selectbox("Writing style", ["Formal academic", "Simple academic", "Clear and concise", "Detailed"])
        language = st.selectbox("Output language", ["English", "Bangla", "Follow my prompt"])
        if st.session_state.conversation_id and st.button("Delete this chat", icon=":material/delete:", width="stretch", type="tertiary"):
            delete_conversation(st.session_state.conversation_id)
            st.session_state.conversation_id = None
            st.session_state.messages = []
            st.rerun()

    st.markdown('<div class="rm-local-note">Local AI · Your conversations stay on this computer</div>', unsafe_allow_html=True)
prompt = st.session_state.pop("pending_prompt", None)
if not st.session_state.messages and not prompt:
    st.markdown("""
    <section class="rm-welcome" aria-label="Start a research conversation">
      <span class="rm-kicker">Your ideas, in focus</span>
      <h1>Where should we begin?</h1>
      <p>Ask a question, shape a paper, or make your next draft clearer.</p>
    </section>
    """, unsafe_allow_html=True)
    with st.form("start_research_chat", clear_on_submit=True):
        entry_col, send_col = st.columns([0.9, 0.1], vertical_alignment="bottom")
        with entry_col:
            first_prompt = st.text_input(
                "Ask ResearchMate",
                placeholder="Ask anything about your research…",
                label_visibility="collapsed",
                key="first_prompt",
            )
        with send_col:
            submitted = st.form_submit_button(
                "", icon=":material/arrow_upward:", type="primary", help="Send prompt"
            )
    if submitted and first_prompt.strip():
        st.session_state.pending_prompt = first_prompt.strip()
        st.rerun()
    st.markdown('<div class="rm-ideas-label">A few ways to get started</div>', unsafe_allow_html=True)
    idea_cols = st.columns(2)
    with idea_cols[0]:
        if st.button("Build a research paper outline", icon=":material/account_tree:", width="stretch", key="idea_outline"):
            st.session_state.pending_prompt = "Help me create a clear outline for a research paper. Ask me for the topic if needed."
            st.rerun()
        if st.button("Improve a paragraph", icon=":material/ink_pen:", width="stretch", key="idea_edit"):
            st.session_state.pending_prompt = "I will share a paragraph. Improve its grammar and clarity without changing the meaning."
            st.rerun()
    with idea_cols[1]:
        if st.button("Explain a difficult concept", icon=":material/lightbulb:", width="stretch", key="idea_explain"):
            st.session_state.pending_prompt = "Explain a difficult academic concept in clear, simple language."
            st.rerun()
        if st.button("Explore a literature review", icon=":material/menu_book:", width="stretch", key="idea_literature"):
            st.session_state.pending_prompt = "Help me plan a literature review. Start by asking for my topic and research question."
            st.rerun()
else:
    if st.session_state.messages or prompt:
        typed_prompt = st.chat_input("Ask ResearchMate anything…")
        if typed_prompt:
            prompt = typed_prompt
for message_index, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"], width="stretch"):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            render_assistant_actions(
                msg["content"], f"{st.session_state.conversation_id}_{message_index}"
            )

if prompt:
    if not st.session_state.conversation_id:
        st.session_state.conversation_id = create_conversation(prompt[:50])
    st.session_state.messages.append({"role": "user", "content": prompt})
    save_message(st.session_state.conversation_id, "user", prompt)
    with st.chat_message("user", width="stretch"):
        st.markdown(prompt)

    system_prompt = build_system_prompt(task, tone, language)
    with st.chat_message("assistant", width="stretch"):
        with st.spinner("Generating with your local model..."):
            try:
                answer = chat_with_ollama(
                    model=model,
                    messages=st.session_state.messages,
                    system_prompt=system_prompt
                )
                st.markdown(answer)
                render_assistant_actions(
                    answer,
                    f"{st.session_state.conversation_id}_{len(st.session_state.messages)}",
                )
                st.download_button(
                    "Download this response (.txt)",
                    data=answer,
                    file_name="researchmate_response.txt",
                    mime="text/plain"
                )
            except Exception as exc:
                answer = f"Could not connect to Ollama: {exc}\n\nCheck that Ollama is running and the model `{model}` is installed."
                st.error(answer)
    st.session_state.messages.append({"role": "assistant", "content": answer})
    save_message(st.session_state.conversation_id, "assistant", answer)
