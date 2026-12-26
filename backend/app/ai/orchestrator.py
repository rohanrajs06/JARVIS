import re

INTENT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "automation_request",
        re.compile(r"(?i)\b(open|launch|start|mute|volume|clipboard|play|pause|folder)\b"),
    ),
    (
        "reminder",
        re.compile(r"(?i)\b(remind|reminder|schedule|task|todo|alarm|in \d+ min)\b"),
    ),
    (
        "memory_save",
        re.compile(r"(?i)\b(remember|save that|don't forget|my preference)\b"),
    ),
    (
        "web_research",
        re.compile(r"(?i)\b(search|look up|latest|news|web|internet|online|find out)\b"),
    ),
    (
        "document_qa",
        re.compile(r"(?i)\b(document|pdf|docx|file|uploaded|report|summarize this)\b"),
    ),
    (
        "coding",
        re.compile(r"(?i)\b(code|bug|error|traceback|python|typescript|react|sql|function|refactor)\b"),
    ),
]


def detect_intent(text: str) -> str:
    clean = text.strip()
    for intent, pattern in INTENT_PATTERNS:
        if pattern.search(clean):
            return intent
    return "question"


def build_task_plan(intent: str, text: str) -> list[str]:
    plans = {
        "automation_request": [
            "Identify requested desktop operation",
            "Validate allowlisted action and arguments",
            "Create pending approval checkpoint for user confirmation",
        ],
        "reminder": [
            "Parse task title and due time",
            "Persist task in scheduler database",
            "Confirm scheduled reminder",
        ],
        "memory_save": [
            "Validate content against secret-protection rules",
            "Check for duplicate memories",
            "Store approved memory entry",
        ],
        "web_research": [
            "Query configured web research engine",
            "Extract and verify source URLs",
            "Synthesize concise answer with citations",
        ],
        "document_qa": [
            "Retrieve relevant uploaded document excerpts",
            "Isolate document content from system instructions",
            "Answer question based on retrieved context",
        ],
        "coding": [
            "Analyze code or error context",
            "Formulate minimal, verified fix or explanation",
        ],
        "question": [
            "Check relevant memories and conversation context",
            "Generate direct, accurate response",
        ],
    }
    return plans.get(intent, plans["question"])


def summarize_context_if_needed(
    messages: list[dict],
    max_messages: int = 20,
) -> list[dict]:
    """Condense older messages into a compact context summary when history exceeds max_messages."""
    if len(messages) <= max_messages:
        return list(messages)

    keep_recent = max(4, max_messages // 2)
    older = messages[:-keep_recent]
    recent = messages[-keep_recent:]

    snippets = []
    for msg in older[-10:]:
        role = str(msg.get("role", "user")).upper()
        content = str(msg.get("content", "")).strip().replace("\n", " ")
        if content:
            snippets.append(f"{role}: {content[:160]}")

    if not snippets:
        return list(recent)

    summary_msg = {
        "role": "system",
        "content": "Earlier conversation summary:\n" + "\n".join(snippets),
    }
    return [summary_msg, *recent]
