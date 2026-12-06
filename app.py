import json
import logging
import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv
from openai import OpenAI, OpenAIError
from streamlit.errors import StreamlitSecretNotFoundError


MODEL = "grok-4.7"
RULES_PATH = Path(__file__).with_name("rules.json")
TOOL = {
    "type": "function",
    "function": {
        "name": "check_eligibility",
        "description": "Load the preliminary discount tracks and their unverified rules.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
    },
}
INSTRUCTIONS = """
אתה מסייע בבדיקה ראשונית של הנחות ארנונה בתל אביב-יפו.
השתמש רק בתשובות ובמידע שהוחזר מהכלי. כתוב בעברית פשוטה וקצרה.
ציין אילו מסלולים עשויים להיות רלוונטיים ומדוע, ואילו מסמכים להכין לפי הכלי בלבד.
ערך TODO: verify פירושו שהמידע אינו מאומת; אמור במפורש שיש לברר אותו בעירייה.
אל תמציא מסלולים, תנאים, מסמכים, אחוזי הנחה או ספי הכנסה. אל תקבע זכאות או
היעדר זכאות כאשר המידע לא מאומת או חסר. אין לבקש מספרי זהות, סיסמאות או קודים.
הבהר שהבדיקה ראשונית, אינה ייעוץ משפטי, ושהעירייה מחליטה.
"""


def check_eligibility(answers):
    """Return candidate tracks, not an eligibility decision."""
    with RULES_PATH.open(encoding="utf-8") as file:
        rules = json.load(file)
    if not isinstance(rules, dict) or not isinstance(rules.get("tracks"), list) or not rules["tracks"]:
        raise ValueError("rules.json must contain a non-empty tracks list")
    return {"answers": answers, "rules": rules}


def ask_grok(api_key, answers):
    client = OpenAI(api_key=api_key, base_url="https://api.x.ai/v1", timeout=60)
    messages = [
        {"role": "system", "content": INSTRUCTIONS},
        {"role": "user", "content": "בדוק את התשובות באמצעות הכלי: " + json.dumps(answers, ensure_ascii=False)},
    ]
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        tools=[TOOL],
        tool_choice={"type": "function", "function": {"name": "check_eligibility"}},
    )
    message = response.choices[0].message
    calls = message.tool_calls or []
    if len(calls) != 1 or calls[0].function.name != "check_eligibility":
        raise ValueError("Grok did not request the expected tool")
    arguments = json.loads(calls[0].function.arguments)
    if arguments != {}:
        raise ValueError("Unexpected tool arguments")
    result = check_eligibility(answers)
    messages.append(message.model_dump(exclude_none=True))
    messages.append({
        "role": "tool",
        "tool_call_id": calls[0].id,
        "content": json.dumps(result, ensure_ascii=False),
    })
    response = client.chat.completions.create(
        model=MODEL, messages=messages, tools=[TOOL], tool_choice="none"
    )
    text = response.choices[0].message.content
    if not text or response.choices[0].finish_reason != "stop":
        raise ValueError("Grok did not return a complete answer")
    return text


def get_api_key():
    load_dotenv()
    if os.getenv("XAI_API_KEY"):
        return os.environ["XAI_API_KEY"]
    try:
        return st.secrets.get("XAI_API_KEY")
    except StreamlitSecretNotFoundError:
        return None


def main():
    st.set_page_config(page_title="בדיקת הנחה בארנונה", layout="centered")
    st.markdown("""
    <style>
    .stApp, [data-testid="stPopoverBody"] {
        direction: rtl;
        text-align: start;
        font-family: Arial, sans-serif;
        font-size: 1.2rem;
        line-height: 1.7;
    }
    .stApp p, .stApp label, .stApp li, .stApp button {
        font-size: 1.2rem;
    }
    </style>
    """, unsafe_allow_html=True)
    st.title("בדיקת הנחה בארנונה לאזרחים ותיקים בתל אביב-יפו")
    st.warning("בדיקה ראשונית בלבד, אינה ייעוץ משפטי. העירייה מחליטה על הזכאות.")
    st.info(
        "תנאי הזכאות והמסמכים עדיין דורשים אימות מול העירייה. "
        "אין להזין מספרי זהות, סיסמאות או קודים חד-פעמיים. "
        "התשובות, כולל מידע על הכנסה ונכות, יישלחו ל-xAI לצורך הבדיקה."
    )

    with st.form("questions"):
        age = st.number_input("מה גילך?", min_value=0, max_value=120, value=None, step=1)
        allowance = st.multiselect(
            "אילו קצבאות או הכנסות מפנסיה יש לך?",
            ["קצבת אזרח ותיק", "השלמת הכנסה", "קצבת נכות", "פנסיה", "אחר", "לא ידוע"],
        )
        household = st.number_input("כמה אנשים גרים במשק הבית?", min_value=1, max_value=20, value=None, step=1)
        income = st.selectbox(
            "מה טווח ההכנסה החודשית של משק הבית? (ש״ח)",
            ["לא ידוע", "עד 4,999", "5,000–9,999", "10,000–14,999", "15,000 ומעלה"],
        )
        disability = st.number_input(
            "מה אחוז הנכות שנקבע לך, אם ידוע?", min_value=0, max_value=100, value=None, step=1
        )
        consent = st.checkbox("אני מסכים/ה לשליחת התשובות ל-xAI לצורך הבדיקה.")
        submitted = st.form_submit_button("בדיקה ראשונית")

    if submitted:
        if not consent:
            st.error("יש לאשר את שליחת התשובות כדי לבצע את הבדיקה.")
            return
        api_key = get_api_key()
        if not api_key:
            st.error("חסר מפתח XAI_API_KEY בהגדרות האפליקציה.")
            return
        answers = {
            "גיל": age if age is not None else "לא ידוע",
            "קצבאות ופנסיה": allowance or ["לא ידוע"],
            "גודל משק הבית": household if household is not None else "לא ידוע",
            "טווח הכנסה חודשית": income,
            "אחוז נכות": disability if disability is not None else "לא ידוע",
        }
        try:
            with st.spinner("מבצעים בדיקה ראשונית..."):
                result = ask_grok(api_key, answers)
        except (OpenAIError, OSError, ValueError, KeyError, IndexError, TypeError) as error:
            logging.error("Preliminary check failed: %s", type(error).__name__)
            st.error("לא ניתן להשלים את הבדיקה. יש לבדוק את הגדרות המפתח והכללים ולנסות שוב.")
            return
        st.subheader("תוצאות הבדיקה הראשונית")
        st.markdown(result)


if __name__ == "__main__":
    main()
