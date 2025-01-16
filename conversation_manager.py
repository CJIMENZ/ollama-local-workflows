# llamaChat/logic/conversation/conversation_manager.py
import uuid
import datetime
import logging

logger = logging.getLogger(__name__)

conversation_history = []
conversation_id = None
conversation_name = "Unnamed Conversation"

def start_new_conversation():
    global conversation_history, conversation_id, conversation_name
    logger.debug(
        "[start_new_conversation] PRE-reset => len(conversation_history)=%d",
        len(conversation_history)
    )

    # Clear the existing list so references update everywhere:
    conversation_history.clear()

    conversation_id = str(uuid.uuid4())
    conversation_name = "Unnamed Conversation"
    logger.info(f"Started a new conversation with ID {conversation_id}")

    logger.debug(
        "[start_new_conversation] POST-reset => len(conversation_history)=%d",
        len(conversation_history)
    )

def add_message(role, content):
    conversation_history.append({"role": role, "content": content})
    logger.debug(f"Added message: role={role}, content={str(content)[:80]}...")

def set_conversation_name(new_name):
    global conversation_name
    conversation_name = new_name

def get_conversation_data():
    global conversation_history, conversation_id, conversation_name

    if conversation_id is None:
        conversation_id = str(uuid.uuid4())
        logger.info(f"Auto-assigned conversation_id={conversation_id}")

    messages_list = []
    for msg in conversation_history:
        cleaned_text = msg["content"]
        if isinstance(msg["content"], list):
            combined_text_chunks = []
            for c in msg["content"]:
                if isinstance(c, dict) and c.get("type") == "text":
                    combined_text_chunks.append(c.get("text", ""))
                elif isinstance(c, str):
                    combined_text_chunks.append(c)
            cleaned_text = " ".join(combined_text_chunks)

        messages_list.append({
            "role": msg["role"],
            "content": cleaned_text
        })

    data = {
        "conversation_id": conversation_id,
        "name": conversation_name,
        "timestamp": datetime.datetime.now().strftime("%m/%d/%y %I:%M%p"),
        "messages": messages_list
    }
    return data

def load_conversation(convo_id, name, start_time_loaded, messages):
    global conversation_history, conversation_id, conversation_name

    logger.debug(
        "[load_conversation] Loading conversation_id=%s, name=%s, messages_count=%d",
        convo_id, name, len(messages)
    )
    conversation_name = name if name else "Unnamed Conversation"

    conversation_history.clear()
    for m in messages:
        conversation_history.append({
            "role": m.get("role", ""),
            "content": m.get("content", "")
        })

    conversation_id = convo_id

    logger.debug(
        "[load_conversation] AFTER => conversation_id=%s, len(conversation_history)=%d",
        conversation_id,
        len(conversation_history)
    )

    if isinstance(start_time_loaded, str):
        try:
            _ = datetime.datetime.strptime(start_time_loaded, "%m/%d/%y %I:%M%p")
        except Exception:
            logger.warning("Could not parse start_time_loaded as datetime; ignoring.")

    logger.info(f"Loaded conversation {conversation_id} with name '{conversation_name}'.")