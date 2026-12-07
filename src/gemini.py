
import streamlit as st
from google import genai


# --------------------------------
# 1. Connect to Gemini
# --------------------------------

def get_gemini_client():

    client = genai.Client(
        api_key=st.secrets["GEMINI_API_KEY"]
    )

    return client


# --------------------------------
# 2. Generate AI Answer
# --------------------------------

def generate_answer(question, context):

    client = get_gemini_client()

    prompt = f"""
You are CampusGPT, an AI-powered college knowledge assistant.

Your task is to answer the user's question using
ONLY the information provided in the context.

IMPORTANT RULES:

1. Do not use outside knowledge.
2. Do not invent facts or information.
3. If the answer is not available in the context,
   say: "This information was not found in the
   uploaded documents."
4. Give clear, simple and well-organized answers.
5. Cite the source number and page number for
   every important factual statement.
6. Use this citation format:
   [Source 1, Page 2]
7. Only cite sources that support your answer.
8. If sources do not provide enough information,
   clearly mention the limitation.

CONTEXT:
{context}

USER QUESTION:
{question}

ANSWER:
"""

    try:

        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=prompt
        )

        if response.text:
            return response.text

        return "Sorry, Gemini did not generate an answer."

    except Exception as error:

        raise RuntimeError(
            f"Gemini API error: {error}"
        )
