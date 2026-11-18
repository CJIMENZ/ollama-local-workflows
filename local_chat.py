"""Talk to a downloaded model through the Ollama loopback API."""
import argparse
import http.client
import json
from conversation_manager import Conversation


def ask(conversation, prompt, *, model="llama3.1:8b", port=11434):
    """Append a turn only after Ollama returns a complete answer."""
    if not prompt.strip():
        raise ValueError("Enter a nonempty prompt")
    if not 1 <= port <= 65535:
        raise ValueError("Port must be between 1 and 65535")
    messages = [*conversation.messages, {"role": "user", "content": prompt}]
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=180)
    try:
        body = json.dumps({"model": model, "messages": messages, "stream": False})
        connection.request("POST", "/api/chat", body, {"Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Ollama returned HTTP {response.status}. Check ollama list and the model name.")
        result = json.load(response)
        reply = result.get("message", {}).get("content")
        if result.get("done") is not True or not isinstance(reply, str) or not reply.strip():
            raise ValueError("Ollama returned an incomplete response")
    finally:
        connection.close()
    conversation.complete_turn(prompt, reply)
    return reply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prompt", nargs="?")
    parser.add_argument("--model", default="llama3.1:8b")
    parser.add_argument("--port", type=int, default=11434)
    args = parser.parse_args()
    history = Conversation()
    try:
        if args.prompt is not None:
            print(ask(history, args.prompt, model=args.model, port=args.port))
            return
        print("Local chat. Type /quit to exit or /new to start a fresh conversation.")
        while True:
            prompt = input("You> ").strip()
            if prompt == "/quit":
                return
            if prompt == "/new":
                history = Conversation()
            elif prompt:
                print(ask(history, prompt, model=args.model, port=args.port))
    except (EOFError, KeyboardInterrupt):
        return
    except (OSError, http.client.HTTPException, RuntimeError, ValueError) as error:
        parser.exit(1, f"Local chat failed: {error}\n")


if __name__ == "__main__":
    main()
