"""In-memory chat history, isolated for each caller."""
class Conversation:
    def __init__(self):
        self.messages = []

    def complete_turn(self, prompt, reply):
        self.messages.extend([{"role": "user", "content": prompt},
                              {"role": "assistant", "content": reply}])
