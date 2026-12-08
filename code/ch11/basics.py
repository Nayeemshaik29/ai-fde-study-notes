"""Tokens, context, messages, temperature, streaming. Run: python code/ch11/basics.py"""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import tiktoken

from common.llm import CHAT_MODEL, chat

# --- 1. Tokens: models read pieces of words, not words ---
enc = tiktoken.get_encoding("cl100k_base")   # an OpenAI tokenizer; every model family has its own
for text in ("Hello world", "Forward deployed engineer", "antidisestablishmentarianism", "123456789"):
    ids = enc.encode(text)
    print(f"{text!r}: {len(ids)} tokens -> {[enc.decode([i]) for i in ids]}")

# --- 2. A request is a list of messages; the response reports token usage ---
reply = chat([
    {"role": "system", "content": "You answer in one short sentence."},
    {"role": "user", "content": "What is a load balancer?"},
])
print("\nmodel:", CHAT_MODEL)
print("answer:", reply.choices[0].message.content)
print("usage: prompt=%d completion=%d" % (reply.usage.prompt_tokens, reply.usage.completion_tokens))
print("finish_reason:", reply.choices[0].finish_reason)

# --- 3. The model has no memory: you must send history again ---
history = [{"role": "user", "content": "My name is Asha. Reply with OK."}]
first = chat(history)
without = chat([{"role": "user", "content": "What is my name?"}], max_tokens=40)
history += [{"role": "assistant", "content": first.choices[0].message.content},
            {"role": "user", "content": "What is my name?"}]
with_history = chat(history, max_tokens=40)
print("\nwithout history:", without.choices[0].message.content.strip())
print("with history   :", with_history.choices[0].message.content.strip())

# --- 4. max_tokens cuts the answer; always check finish_reason ---
cut = chat([{"role": "user", "content": "Explain DNS in detail."}], max_tokens=12)
print("\ncut off:", repr(cut.choices[0].message.content), "| finish_reason:", cut.choices[0].finish_reason)

# --- 5. Streaming: show text as it arrives ---
start, first_token_at, pieces = time.perf_counter(), None, []
for chunk in chat([{"role": "user", "content": "List three HTTP verbs."}], stream=True):
    piece = chunk.choices[0].delta.content or "" if chunk.choices else ""
    if piece and first_token_at is None:
        first_token_at = time.perf_counter() - start
    pieces.append(piece)
print(f"\nfirst token after {first_token_at:.2f}s, finished after {time.perf_counter() - start:.2f}s")
print("".join(pieces).strip())
