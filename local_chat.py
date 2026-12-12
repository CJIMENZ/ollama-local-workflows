"""Talk to a downloaded model through the Ollama loopback API."""
import argparse
import http.client
import json

from conversation_manager import Conversation


PATHS = {"ollama": "/api/chat", "openai": "/v1/chat/completions"}
MAX_RESPONSE_BYTES = 4 * 1024 * 1024


def _object(value):
    if not isinstance(value, dict):
        raise ValueError("Expected a JSON object from the chat server")
    return value


def _parse(raw):
    event = _object(json.loads(raw))
    if "error" in event:
        raise RuntimeError("Chat server reported an error. Check the model and server logs.")
    return event


def _part(event, api, streaming):
    """Extract a text fragment and check for a normal stop."""
    if api == "ollama":
        message = _object(event.get("message"))
        text = message.get("content")
        done = event.get("done")
        reason = event.get("done_reason")
        if not isinstance(done, bool):
            raise ValueError("Missing Ollama completion flag")
    else:
        choices = event.get("choices")
        if not isinstance(choices, list) or len(choices) != 1:
            raise ValueError("Expected a single chat completion")
        choice = _object(choices[0])
        message = _object(choice.get("delta" if streaming else "message"))
        # Role and stop events may have no text.
        text = message.get("content", "")
        reason = choice.get("finish_reason")
        done = reason == "stop"
    if reason not in (None, "stop"):
        raise ValueError("Generation ended without a normal stop")
    if not isinstance(text, str):
        raise ValueError("Expected text from the chat server")
    return text, done


def _read_reply(response, api, on_chunk):
    remaining = MAX_RESPONSE_BYTES
    if on_chunk is None:
        raw = response.read(remaining + 1)
        if len(raw) > remaining:
            raise ValueError("Chat response exceeds size limit")
        text, done = _part(_parse(raw), api, False)
        if not done:
            raise ValueError("Incomplete chat response")
        return text

    chunks = []
    stopped = False
    while raw := response.readline(remaining + 1):
        remaining -= len(raw)
        if remaining < 0:
            raise ValueError("Chat response exceeds size limit")
        raw = raw.strip()
        if not raw:
            continue
        if api == "openai":
            # Ollama emits one data line per server-sent event.
            if raw.startswith(b":"):
                continue
            if not raw.startswith(b"data:"):
                raise ValueError("Expected a chat completion event")
            raw = raw[5:].strip()
            if raw == b"[DONE]" and stopped:
                return "".join(chunks)
            if stopped or raw == b"[DONE]":
                raise ValueError("Unexpected chat completion sequence")
        text, stopped = _part(_parse(raw), api, True)
        if text:
            on_chunk(text)
            chunks.append(text)
        if stopped and api == "ollama":
            return "".join(chunks)
    raise ValueError("Stream ended before completion")


def ask(conversation, prompt, *, model="llama3.1:8b", port=11434, api="ollama",
        on_chunk=None, timeout=180):
    """Return a complete reply. Supply a callback to receive text as it arrives."""
    if not prompt.strip():
        raise ValueError("Enter a nonempty prompt")
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535")
    if api not in PATHS:
        raise ValueError("Choose ollama or openai")
    if not model.strip() or model.strip().lower().endswith((":cloud", "-cloud")):
        raise ValueError("Choose a downloaded local model from ollama list")
    if not 0 < timeout <= 3600:
        raise ValueError("Timeout must be positive and at most 3600 seconds")
    messages = [*conversation.messages, {"role": "user", "content": prompt}]
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        body = json.dumps({"model": model, "messages": messages, "stream": on_chunk is not None})
        connection.request("POST", PATHS[api], body, {"Content-Type": "application/json"})
        with connection.getresponse() as response:
            if response.status != 200:
                raise RuntimeError(
                    f"Chat server returned HTTP {response.status}. Check ollama list and the model name."
                )
            reply = _read_reply(response, api, on_chunk)
    finally:
        connection.close()
    if not reply.strip():
        raise ValueError("Chat server returned an empty reply")
    conversation.complete_turn(prompt, reply)
    return reply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?")
    parser.add_argument("--model", default="llama3.1:8b")
    parser.add_argument("--port", type=int, default=11434)
    parser.add_argument("--api", choices=PATHS, default="ollama", help="Local API format")
    parser.add_argument("--stream", action="store_true", help="Print text as it arrives")
    parser.add_argument("--timeout", type=float, default=180, help="Socket timeout in seconds")
    args = parser.parse_args()
    history = Conversation()

    def show(prompt):
        def write(text):
            print(text, end="", flush=True)

        reply = ask(history, prompt, model=args.model, port=args.port, api=args.api,
                    timeout=args.timeout, on_chunk=write if args.stream else None)
        print("" if args.stream else reply)

    try:
        if args.prompt is not None:
            show(args.prompt)
            return
        print("Local chat. Type /quit to exit or /new to start a fresh conversation.")
        while True:
            prompt = input("You> ").strip()
            if prompt == "/quit":
                return
            if prompt == "/new":
                history = Conversation()
            elif prompt:
                show(prompt)
    except (EOFError, KeyboardInterrupt):
        return
    except (OSError, http.client.HTTPException, RuntimeError, ValueError) as error:
        parser.exit(1, f"Local chat failed: {error}\n")


if __name__ == "__main__":
    main()
