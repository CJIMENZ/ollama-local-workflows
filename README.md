# Ollama local workflows

Run a multi-turn chatbot on your computer or call the same Python function from an existing application. This project grew from my 2025 desktop chatbot. The original ran Transformers locally. This edition adds an Ollama HTTP client and keeps a separate conversation for each caller.

To search local notes offline and get exact file and line citations, use the [offline retrieval kit](https://cjimenz.github.io/CJIMENZ/kits/#retrieval-recipes). To trace a streamed request with this client, follow the [Module 09 exercise](https://github.com/CJIMENZ/ai-coffee-shop-course/blob/main/labs.md#module-09) or find another task in the [agent guide](https://github.com/CJIMENZ/CJIMENZ/blob/main/AGENTS.md).

## Verify offline

From the project directory, run the following with Python 3.10 or later.

```sh
python3 -m unittest -v
```

The tests start a temporary server on loopback and use fixed replies. They check both API formats, streamed output, and recovery from interrupted responses. No packages, model, API key, or Ollama installation are needed.

## Run a chat

Install [Ollama](https://ollama.com/download) and start the server in another terminal. For local-only inference, [disable cloud features](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features) on the **server**. If Ollama is already running, stop it before starting a new instance. In a POSIX shell, run

```sh
OLLAMA_NO_CLOUD=1 ollama serve
```

In the project directory, run `ollama list` to see installed models. If you need a model, download one while online with `ollama pull llama3.1:8b`. Use the exact name of a downloaded model with `--model`. The default is `llama3.1:8b`.

```sh
python3 local_chat.py
```

Ask a question and follow up in the same session. Type `/new` to clear the conversation or `/quit` to exit. Omit the prompt on any command below for an interactive session.

## Stream a reply

Try the same task over either API. Both commands print the answer as it arrives.

```sh
python3 local_chat.py --stream --model llama3.1:8b "Summarize in five words: The last train leaves at midnight."
python3 local_chat.py --stream --api openai --model llama3.1:8b "Summarize in five words: The last train leaves at midnight."
```

| Option | Local POST path | Stream format |
| --- | --- | --- |
| `--api ollama` (default) | [`/api/chat`](https://docs.ollama.com/api/chat) | [Newline-delimited JSON](https://docs.ollama.com/api/streaming) |
| `--api openai` | [`/v1/chat/completions`](https://docs.ollama.com/api/openai-compatibility) | Ollama's single-line server-sent events |

The client connects directly to `127.0.0.1:11434` for both formats. It never follows redirects or sends credentials. Set `--port` for another trusted local server. The client rejects common cloud model suffixes (`:cloud` and `-cloud`). The server controls where inference happens and what gets logged. Use interactive mode to keep prompts out of shell history.

## Use it in your application

Copy `local_chat.py` and `conversation_manager.py` alongside your Python code. Pass a callback to receive text fragments. Without a callback, `ask` requests a single JSON response. Both modes return the complete answer.

```python
from local_chat import Conversation, ask

session = Conversation()
notes = "The greenhouse sensor passed calibration. Lee will check the battery Friday."
print(ask(session, "Extract the action item and its owner from these notes:\n" + notes))

def display(fragment):
    print(fragment, end="", flush=True)

checklist = ask(session, "Format that action item as a checklist.", on_chunk=display)
print()
```

Use `api="openai"` for the local compatibility endpoint. Pass `model=`, `port=`, and `timeout=` to override the defaults. Each request includes the full conversation. Keep one in-memory session per workflow, serialize its turns, and start a fresh session before exceeding the model's context window.

## Handle failures

The client limits each response to 4 MiB including stream framing. The socket timeout defaults to 180 seconds per blocking operation. Adjust it with `--timeout` in seconds, up to 3600. A stream can take longer overall.

An HTTP error, incomplete stream, abnormal stop, empty reply, or callback exception leaves the session unchanged. Treat fragments as provisional until `ask` returns. If the connection fails, check that Ollama is running on the specified port. For HTTP 404, check `ollama list` and the model name.
