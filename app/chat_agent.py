"""Conversational LLM — no tools, no CRM, no calendar."""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Tuple

from openai import OpenAI

from app.config import build_system_prompt

_client: OpenAI | None = None
_MAX_HISTORY_TURNS = 24  # pairs of user/assistant ≈ 12 each


def _contains_any(text: str, keywords: List[str]) -> bool:
    t = text.lower()
    return any(k.lower() in t for k in keywords)


def _detect_requested_sections(user_message: str) -> set[str]:
    """
    Lightweight intent detection so we don't include irrelevant sections.
    """
    t = user_message.lower()
    sections: set[str] = set()

    wants_contact = _contains_any(t, ["email", "e-mail", "phone", "cell", "contact", "po box", "p.o. box", "address"])
    wants_canteen = _contains_any(t, ["canteen", "lunch", "food", "meal"])
    wants_payment_methods = _contains_any(
        t,
        [
            "payment method",
            "payment methods",
            "how to pay",
            "how to pay",
            "pay",
            "paid",
            "instalment",
            "installment",
            "mobile money",
            "school pay",
            "visa",
            "atlasmara",
            "fnb",
            "stanbic",
            "zanaco",
            "bank",
            "account",
        ],
    )

    wants_registration = _contains_any(t, ["registration", "register", "admission fee", "registration fee", "enrol", "enroll"])
    wants_fees = _contains_any(t, ["fees", "fee", "school fees", "term", "tuition", "price", "cost", "amount", "how much"])
    wants_uniform = _contains_any(t, ["uniform"])
    wants_stationery = _contains_any(t, ["stationery", "stationaries", "books", "book", "supplies"])
    wants_instalments = _contains_any(t, ["instalment", "installment", "due on", "due between", "opening day"])

    # "Take admission" implies an admission cost package (fees + instalments + uniform + stationery),
    # but "admission fee/registration fees" alone should stay focused on fees/registration.
    takes_admission = _contains_any(t, ["take admission", "admission in", "admit", "join school", "enrol", "enroll"])

    if wants_contact:
        sections.add("contact")
    if wants_canteen:
        sections.add("canteen")

    if wants_registration:
        sections.add("registration")
    if wants_fees or takes_admission:
        sections.add("school_fees")
    if wants_instalments or takes_admission:
        sections.add("instalment_schedule")

    if wants_uniform or takes_admission:
        sections.add("uniform")
    if wants_stationery or takes_admission:
        sections.add("stationery")

    if wants_payment_methods:
        sections.add("payment_methods")

    return sections


def _detect_grade_context(user_message: str) -> dict[str, str | bool]:
    t = user_message.lower()

    # Pre-school
    is_pre_school = _contains_any(t, ["pre-school", "preschool", "pre school", "nursery", "baby", "middle", "reception"])
    pre_school_subtype: str | None = None
    if _contains_any(t, ["baby", "middle"]):
        pre_school_subtype = "Baby/Middle"
    elif "reception" in t:
        pre_school_subtype = "Reception"

    # Lower/Upper primary
    is_upper_primary = _contains_any(t, ["upper primary", "grades 5", "grade 5", "grade 6", "grade 7", "gr 5", "gr 6", "gr 7"])
    upper_primary_grade7 = _contains_any(t, ["grade 7", "gr 7"])
    upper_primary_grade5_6 = _contains_any(t, ["grade 5", "grade 6", "gr 5", "gr 6", "grades 5", "grades 6"])

    # Explicit grade numbers
    grade_match = re.search(r"\bgrade\s*(\d+)\b", t)
    grade_num = int(grade_match.group(1)) if grade_match else None

    if grade_num is not None:
        if grade_num <= 4:
            is_upper_primary = False
        elif grade_num >= 5:
            is_upper_primary = True
            upper_primary_grade7 = grade_num == 7
            upper_primary_grade5_6 = grade_num in (5, 6)

    return {
        "is_pre_school": is_pre_school,
        "pre_school_subtype": pre_school_subtype,
        "is_upper_primary": is_upper_primary,
        "upper_primary_grade7": bool(upper_primary_grade7),
        "upper_primary_grade5_6": bool(upper_primary_grade5_6),
    }


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    return _client


def run_chat_turn(
    user_message: str,
    history: List[Dict[str, str]],
) -> Tuple[str, List[Dict[str, str]]]:
    """
    Run one turn: system prompt + history + user message → assistant reply.
    history: [{"role": "user"|"assistant", "content": "..."}, ...]
    """
    client = _get_client()
    system = build_system_prompt()
    # Trim history early so we can use recent conversation context for grade detection.
    trimmed = history[-(_MAX_HISTORY_TURNS * 2) :] if history else []
    sections = _detect_requested_sections(user_message)

    # Grade context often comes from earlier messages (follow-ups like "uniform and stationery").
    recent_user_text = " ".join(
        [user_message]
        + [
            m.get("content", "")
            for m in trimmed
            if (m.get("role") == "user" and m.get("content"))
        ]
    )
    grade_ctx = _detect_grade_context(recent_user_text)

    # Add explicit constraints so the model only includes what the user asked for.
    constraints: str = (
        "Response constraints (follow strictly):\n"
        f"- Allowed sections: {', '.join(sorted(sections)) if sections else 'none detected'}.\n"
        "- If a section is not in the allowed list, do not include it.\n"
        "- If the user asks for admission/fees/registration but the grade is not clear, ask one short question to clarify the grade.\n"
        "- Pre-School stationery depends on subtype: Baby/Middle vs Reception.\n"
        "- Upper Primary fees/stationery depend on whether it is Grade 5–6 or Grade 7.\n"
    )

    if grade_ctx["is_pre_school"] and grade_ctx["pre_school_subtype"] is None and "stationery" in sections:
        constraints += "- For Pre-School stationery, ask: 'Is your child Baby/Middle or Reception?' Do not quote stationery until clarified.\n"
    if grade_ctx["is_upper_primary"] and not (grade_ctx["upper_primary_grade7"] or grade_ctx["upper_primary_grade5_6"]):
        constraints += "- For Upper Primary without specifying Grade 5–6 vs Grade 7, include both ranges for fees/stationery.\n"

    messages: List[Dict[str, Any]] = [{"role": "system", "content": system}]
    messages.append({"role": "system", "content": constraints})
    for m in trimmed:
        role = m.get("role")
        content = m.get("content", "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_message.strip()})

    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=messages,
        temperature=0.4,
    )
    reply = (response.choices[0].message.content or "").strip()

    new_history = list(trimmed)
    new_history.append({"role": "user", "content": user_message.strip()})
    new_history.append({"role": "assistant", "content": reply})
    return reply, new_history
