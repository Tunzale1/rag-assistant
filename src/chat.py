from . import config
from .generate import answer, _chat

MAX_TURNS = 3          # how many previous exchanges the rewriter sees
META_SEPARATOR = "\n\n---\n"   # everything after this in a reply is UI metadata, not answer text

CONDENSE_SYSTEM = (
    "You rewrite follow-up questions. You are given a short conversation and a follow-up "
    "question. Rewrite the follow-up as ONE self-contained question that can be understood "
    "without the conversation. Replace pronouns and vague references (it, that, they, "
    "'and for the other one') with the specific things they refer to. If the question is "
    "already self-contained, return it unchanged. Output ONLY the question, nothing else."
)


def _text(content):
    """Gradio may give message content as a string or as a list of parts."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    return str(content or "")


def to_pairs(history):
    """Normalise Gradio history (list of [user, bot] pairs OR list of role/content dicts)
    into [(user, assistant_answer_text)], dropping the UI metadata after META_SEPARATOR."""
    pairs, pending_user = [], None
    for item in history or []:
        if isinstance(item, dict):
            role, text = item.get("role"), _text(item.get("content"))
            if role == "user":
                pending_user = text
            elif role == "assistant" and pending_user is not None:
                pairs.append((pending_user, text.split(META_SEPARATOR)[0]))
                pending_user = None
        else:
            user, bot = item
            pairs.append((_text(user), _text(bot).split(META_SEPARATOR)[0]))
    return pairs


def condense_question(pairs, question):
    pairs = pairs[-MAX_TURNS:]
    if not pairs:
        return question
    convo = "\n".join(f"User: {u}\nAssistant: {a[:300]}" for u, a in pairs)
    prompt = f"CONVERSATION:\n{convo}\n\nFOLLOW-UP QUESTION:\n{question}\n\nSTANDALONE QUESTION:"
    lines = [l.strip().strip('"') for l in _chat(CONDENSE_SYSTEM, prompt).splitlines() if l.strip()]
    # a small model can ramble: fall back to the user's own words if the rewrite looks wrong
    if not lines or len(lines[0]) > 300:
        return question
    return lines[0]


def respond(question, pairs, use_retrieval=True, k=config.TOP_K, rerank=None):
    standalone = condense_question(pairs, question)
    return standalone, answer(standalone, use_retrieval=use_retrieval, k=k, rerank=rerank)


def format_reply(result, original_question, standalone):
    """Answer text followed (after META_SEPARATOR) by search note and sources."""
    meta = []
    if standalone.strip() != original_question.strip():
        meta.append(f"*Searched as:* {standalone}")
    if result["mode"] == "no_retrieval":
        meta.append("**Retrieval is OFF.** This answer comes from the model's own knowledge, with no sources.")
    elif result["sources"]:
        meta.append("**Sources (retrieved context):**\n" + "\n".join(
            f"- `{s['chunk_id']}` ({s['section']}, similarity {s['score']})" for s in result["sources"]))
    elif result["gated"]:
        meta.append("**Sources:** none. No document passage was relevant enough.")
    else:
        meta.append("**Sources:** none. The retrieved passages did not contain the answer.")
    return result["answer"] + META_SEPARATOR + "\n\n".join(meta)