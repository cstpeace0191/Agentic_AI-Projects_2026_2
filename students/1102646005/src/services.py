"""External model and search APIs used by the Mixing Optimization Agent.

Set LLM_PROVIDER=gemini or LLM_PROVIDER=nvidia in .env.
Exa is optional and is only called when search_external_knowledge() is used.
"""
import json
import os
import requests
from dotenv import load_dotenv

load_dotenv()


def generate_text(prompt: str, json_mode: bool = False) -> str:
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()

    if provider == "gemini":
        from google import genai

        api_key = os.getenv("GOOGLE_API_KEY")
        if not api_key:
            raise RuntimeError("Set GOOGLE_API_KEY in your .env file.")
        client = genai.Client(api_key=api_key)
        config = {"response_mime_type": "application/json"} if json_mode else None
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            contents=prompt,
            config=config
        )
        if not response.text:
            raise RuntimeError("Gemini returned an empty response.")
        return response.text

    if provider in ("nvidia", "deepseek"):
        from openai import OpenAI

        api_key = os.getenv("NVIDIA_API_KEY")
        if not api_key:
            raise RuntimeError("Set NVIDIA_API_KEY in your .env file.")
        client = OpenAI(
            base_url="https://integrate.api.nvidia.com/v1",
            api_key=api_key
        )
        kwargs = {}
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        response = client.chat.completions.create(
            model=os.getenv("NVIDIA_MODEL", "deepseek-ai/deepseek-v4.1-flash"),
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2,
            max_tokens=1200,
            **kwargs
        )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("NVIDIA model returned an empty response.")
        return content

    raise ValueError("LLM_PROVIDER must be 'gemini' or 'nvidia'.")


def search_external_knowledge(query: str, num_results: int = 5) -> list:
    """Optional Exa search API. Not required for the core simulation loop."""
    api_key = os.getenv("EXA_API_KEY")
    if not api_key:
        raise RuntimeError("Set EXA_API_KEY to use Exa search.")
    response = requests.post(
        "https://api.exa.ai/search",
        headers={
            "x-api-key": api_key,
            "Content-Type": "application/json"
        },
        json={
            "query": query,
            "type": "auto",
            "numResults": max(1, min(int(num_results), 10)),
            "contents": {"highlights": True}
        },
        timeout=30
    )
    response.raise_for_status()
    return response.json().get("results", [])
