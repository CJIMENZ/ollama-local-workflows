# Ollama local workflows

Run a multi-turn chatbot on your computer or call the same Python function from an existing application. This project grew from my 2025 desktop chatbot. The original ran Transformers locally. This edition adds an Ollama HTTP client and keeps a separate conversation for each caller.

## Run a chat

Install [Ollama](https://ollama.com/download) and Python 3.10 or later. Start the Ollama app, or run `ollama serve` in another terminal. Download the model once, then start the client from this project directory.

```sh
ollama pull llama3.1:8b
python3 local_chat.py
```

Ask a question and follow up in the same session. Type `/new` to clear the conversation or `/quit` to exit. For one request, try `python3 local_chat.py "Give me three ways to reuse rainwater."`

## Use it in your application

Copy `local_chat.py` and `conversation_manager.py` alongside your Python code. No Python package installation or API key is required.

```python
from local_chat import Conversation, ask

session = Conversation()
notes = "The greenhouse sensor passed calibration. Lee will check the battery Friday."
print(ask(session, "Extract the action item and its owner from these notes:\n" + notes))
print(ask(session, "Format that action item as a checklist."))
```

The client sends the session history to `POST http://127.0.0.1:11434/api/chat`. Pass `port=11435` if your local server listens on a different port. Use a downloaded local model for offline inference. Choose another installed model with `--model` in the terminal or `model=` in Python. Each conversation lives in process memory. Use one instance per independent workflow and serialize turns within a session. Long conversations are bounded by the model’s context window.

[Ollama chat API](https://docs.ollama.com/api/chat)

## Verify

Run `python3 -m unittest -v`. The tests use a local stand-in for Ollama and require no model download.
