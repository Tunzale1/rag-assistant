"""Chat UI for the Nordvale document assistant.   Run:  python app.py"""
import gradio as gr

from src import config
from src.chat import format_reply, respond, to_pairs

DESCRIPTION = """Ask questions about the fictional **Nordvale Robotics** documents
(employee handbook, NV-300 manual, IT security policy, company FAQ, a PDF quick-start card
and a careers web page). Follow-up questions work: the assistant remembers the last few turns.

Try: *How many weeks of paid parental leave do primary caregivers get?* then
*And for secondary caregivers?*. Then switch **Use retrieval** off and ask again to see
what the model says without the documents."""


def chat_fn(message, history, use_retrieval, k, rerank):
    standalone, result = respond(message, to_pairs(history), use_retrieval=use_retrieval,
                                 k=int(k), rerank=rerank)
    return format_reply(result, message, standalone)


inputs = [
    gr.Checkbox(value=True, label="Use retrieval (RAG)"),
    gr.Slider(1, 8, value=config.TOP_K, step=1, label="Chunks retrieved (k)"),
    gr.Checkbox(value=config.USE_RERANK, label="Re-rank candidates"),
]

try:
    demo = gr.ChatInterface(fn=chat_fn, additional_inputs=inputs, type="messages",
                            title="Nordvale Document Q&A (RAG)", description=DESCRIPTION)
except TypeError:   # newer Gradio versions only support the messages format
    demo = gr.ChatInterface(fn=chat_fn, additional_inputs=inputs,
                            title="Nordvale Document Q&A (RAG)", description=DESCRIPTION)

if __name__ == "__main__":
    demo.launch()