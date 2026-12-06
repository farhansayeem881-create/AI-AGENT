import streamlit as st
import streamlit.components.v1 as components
import json
from core.ai_engine import chat_with_ollama, list_local_models
from core.database import init_db, save_message, get_conversations, get_messages, create_conversation, delete_conversation
from features.prompts import build_system_prompt


def render_copy_button(text, key):
    """Render a small browser-side copy button for a reply."""
    safe_text = json.dumps(text).replace("<", "\\u003c")
    components.html(f"""
        <button id="copy-{key}" title="Copy reply" aria-label="Copy reply"
            style="border:1px solid #d0d7de;background:transparent;border-radius:6px;
                   padding:5px 9px;cursor:pointer;font-size:15px;line-height:1;">
            📋
        </button>
        <script>
        const button = document.getElementById("copy-{key}");
        const reply = {safe_text};
        button.addEventListener("click", async () => {{
            try {{
                await navigator.clipboard.writeText(reply);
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
            button.textContent = "✓";
            setTimeout(() => button.textContent = "📋", 1200);
        }});
        </script>
    """, height=40)

st.set_page_config(page_title="ResearchMate AI", page_icon="📚", layout="wide")
init_db()

st.markdown("""
<style>
.block-container {max-width: 1100px; padding-top: 2rem;}
[data-testid="stSidebar"] {border-right: 1px solid rgba(128,128,128,.2);}
.rm-subtitle {color: #8b8b8b; margin-top: -12px;}
</style>
""", unsafe_allow_html=True)

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.title("📚 ResearchMate")
    st.caption("Your local academic writing assistant")
    if st.button("＋ New chat", use_container_width=True):
        st.session_state.conversation_id = create_conversation("New conversation")
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.subheader("Settings")
    models = list_local_models()
    default_model = "qwen2.5:3b"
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
    st.caption("Runs through Ollama on this computer. No cloud API is used.")
    st.divider()
    st.subheader("Recent chats")
    conversations = get_conversations()
    for conv_id, title, updated in conversations:
        label = title[:28] + ("…" if len(title) > 28 else "")
        if st.button(label or "Untitled", key=f"conv_{conv_id}", use_container_width=True):
            st.session_state.conversation_id = conv_id
            st.session_state.messages = get_messages(conv_id)
            st.rerun()
    if st.session_state.conversation_id and st.button("Delete current chat", use_container_width=True):
        delete_conversation(st.session_state.conversation_id)
        st.session_state.conversation_id = None
        st.session_state.messages = []
        st.rerun()

st.title("ResearchMate AI")
st.markdown('<p class="rm-subtitle">A private, local assistant for assignments and research writing.</p>', unsafe_allow_html=True)

if not st.session_state.messages:
    st.info("Start by choosing a writing task in the sidebar and entering your prompt below.")
    with st.expander("Example prompts"):
        st.markdown("""
        - Explain the role of artificial intelligence in higher education in simple academic language.
        - Help me create an outline for a research paper about student use of generative AI.
        - Improve the grammar and clarity of the paragraph I provide without changing its meaning.
        - Summarize the following text into five key points.
        """)

for message_index, msg in enumerate(st.session_state.messages):
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant":
            render_copy_button(msg["content"], f"history-{message_index}")

prompt = st.chat_input("Ask ResearchMate to help with your assignment or research...")
if prompt:
    if not st.session_state.conversation_id:
        st.session_state.conversation_id = create_conversation(prompt[:50])
    st.session_state.messages.append({"role": "user", "content": prompt})
    save_message(st.session_state.conversation_id, "user", prompt)
    with st.chat_message("user"):
        st.markdown(prompt)

    system_prompt = build_system_prompt(task, tone, language)
    with st.chat_message("assistant"):
        with st.spinner("Generating with your local model..."):
            try:
                answer = chat_with_ollama(
                    model=model,
                    messages=st.session_state.messages,
                    system_prompt=system_prompt
                )
                st.markdown(answer)
                render_copy_button(answer, "latest")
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
