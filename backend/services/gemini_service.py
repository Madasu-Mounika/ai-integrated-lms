"""Modular Google Gemini API service with strict response validation."""

import json
import re
from flask import current_app
from google import genai
from google.genai import types


class GeminiServiceError(Exception):
    """Raised when Gemini configuration, network call, or response validation fails."""

    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _get_client():
    """Construct a Gemini API client using configured credentials."""
    api_key = (current_app.config.get("GEMINI_API_KEY") or "").strip()
    if not api_key or api_key == "your-google-gemini-api-key-here":
        raise GeminiServiceError(
            "GEMINI_API_KEY is not configured. Please set it in backend/.env.",
            status_code=503,
        )
    return genai.Client(api_key=api_key)


def _get_model_name() -> str:
    """Return configured Gemini model identifier."""
    return (current_app.config.get("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()


def _extract_json_text(raw_text: str) -> str:
    """Strip optional markdown code fences and isolate JSON payload."""
    cleaned = (raw_text or "").strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    return cleaned


def _normalize_question_item(item: dict, expected_type: str) -> dict | None:
    """Validate and normalize a single question dictionary from Gemini output."""
    if not isinstance(item, dict):
        return None

    q_text = str(item.get("question") or "").strip()
    explanation = str(item.get("explanation") or "").strip()
    raw_type = str(item.get("question_type") or expected_type).strip().lower()
    if raw_type not in {"mcq", "true_false"}:
        raw_type = "true_false" if expected_type == "true_false" else "mcq"

    if not q_text:
        return None

    if raw_type == "true_false":
        raw_answer = str(item.get("correct_answer") or "").strip().lower()
        if raw_answer in {"true", "t", "1", "yes"}:
            correct_answer = "True"
        elif raw_answer in {"false", "f", "0", "no"}:
            correct_answer = "False"
        else:
            return None
        options = ["True", "False"]
    else:
        raw_options = item.get("options")
        if not isinstance(raw_options, list):
            return None
        options = []
        seen_opts = set()
        for opt in raw_options:
            opt_str = str(opt).strip()
            if opt_str and opt_str.lower() not in seen_opts:
                options.append(opt_str)
                seen_opts.add(opt_str.lower())
        if len(options) != 4:
            return None

        raw_answer = str(item.get("correct_answer") or "").strip()
        matched_answer = next(
            (opt for opt in options if opt.lower() == raw_answer.lower()),
            None,
        )
        if matched_answer is None:
            return None
        correct_answer = matched_answer

    if not explanation:
        explanation = f"The correct answer is '{correct_answer}'."

    return {
        "question_type": raw_type,
        "question": q_text,
        "options": options,
        "correct_answer": correct_answer,
        "explanation": explanation,
    }


def validate_quiz_response(raw_text: str, requested_type: str) -> list[dict]:
    """Parse and validate Gemini JSON quiz output into normalized non-duplicate questions."""
    json_str = _extract_json_text(raw_text)
    if not json_str:
        raise GeminiServiceError("AI returned an empty response.", status_code=502)

    try:
        parsed = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise GeminiServiceError(
            f"AI returned malformed JSON: {exc.msg}.",
            status_code=502,
        ) from exc

    raw_questions = parsed.get("questions") if isinstance(parsed, dict) else parsed
    if not isinstance(raw_questions, list):
        raise GeminiServiceError(
            "AI response did not contain a valid 'questions' list.",
            status_code=502,
        )

    validated = []
    seen_questions = set()
    for item in raw_questions:
        normalized = _normalize_question_item(item, requested_type)
        if not normalized:
            continue
        dedupe_key = re.sub(r"\s+", " ", normalized["question"].lower())
        if dedupe_key in seen_questions:
            continue
        seen_questions.add(dedupe_key)
        validated.append(normalized)

    if not validated:
        raise GeminiServiceError(
            "AI response did not contain any valid questions matching the required schema.",
            status_code=502,
        )

    return validated


def generate_quiz_questions(
    topic: str,
    content: str = "",
    num_questions: int = 5,
    difficulty: str = "medium",
    question_type: str = "mcq",
    exclude_questions: list[str] | None = None,
) -> list[dict]:
    """Generate structured, validated quiz questions using Google Gemini."""
    client = _get_client()
    model_name = _get_model_name()

    type_instruction = (
        "All questions must be 4-option multiple-choice questions (question_type: 'mcq') with exactly 4 distinct options."
        if question_type == "mcq"
        else "All questions must be True/False questions (question_type: 'true_false') with options strictly ['True', 'False'] and correct_answer strictly 'True' or 'False'."
        if question_type == "true_false"
        else "Include a balanced mix of 4-option MCQs (question_type: 'mcq') and True/False questions (question_type: 'true_false')."
    )

    exclude_block = ""
    if exclude_questions:
        joined = "\n".join(f"- {q}" for q in exclude_questions[:30])
        exclude_block = f"\nDo NOT repeat or closely paraphrase any of these existing questions:\n{joined}\n"

    source_block = (
        f"\nBase the questions primarily on this study material:\n\"\"\"\n{content[:10000]}\n\"\"\"\n"
        if content.strip()
        else "\nGenerate conceptually accurate, curriculum-grade questions for this topic.\n"
    )

    prompt = f"""You are an expert academic assessment designer.
Generate exactly {num_questions} unique, non-repetitive quiz questions on the topic: "{topic}".
Difficulty level: {difficulty.upper()}.
{type_instruction}
{source_block}
{exclude_block}
Return ONLY valid JSON matching this exact schema:
{{
  "questions": [
    {{
      "question_type": "mcq" or "true_false",
      "question": "Clear, unambiguous question text",
      "options": ["Option A", "Option B", "Option C", "Option D"] or ["True", "False"],
      "correct_answer": "Exact string matching one of the options",
      "explanation": "Concise 1-2 sentence explanation of why the answer is correct"
    }}
  ]
}}"""

    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.5,
            ),
        )
    except Exception as exc:
        err_msg = str(exc)
        status = 429 if "429" in err_msg or "quota" in err_msg.lower() else 502
        raise GeminiServiceError(
            f"Gemini API request failed: {err_msg}",
            status_code=status,
        ) from exc

    questions = validate_quiz_response(response.text or "", question_type)
    return questions[:num_questions]


def _normalize_slide_points(item: dict) -> list[dict]:
    """Normalize rich teaching points (or fallback string bullets) for a slide."""
    points = []
    raw_points = item.get("points")
    if isinstance(raw_points, list):
        for pt in raw_points:
            if isinstance(pt, dict):
                heading = str(pt.get("heading") or "").strip()
                detail = str(pt.get("detail") or "").strip()
                if heading and detail:
                    points.append({"heading": heading[:70], "detail": detail[:240]})
                elif detail or heading:
                    text = detail or heading
                    points.append({"heading": "", "detail": text[:240]})
            elif isinstance(pt, str) and pt.strip():
                points.append({"heading": "", "detail": pt.strip()[:240]})

    if not points and isinstance(item.get("bullets"), list):
        for b in item["bullets"]:
            b_str = str(b).strip()
            if b_str:
                points.append({"heading": "", "detail": b_str[:240]})

    return points[:4]


def _normalize_slide_visual(item: dict, slide_title: str, points: list[dict]) -> dict:
    """Normalize slide diagram metadata or build a sensible visual from the slide points."""
    allowed_types = {"flow", "layers", "concept_map", "comparison"}
    raw_visual = item.get("visual") if isinstance(item.get("visual"), dict) else {}

    v_type = str(raw_visual.get("type") or "flow").strip().lower()
    if v_type not in allowed_types:
        v_type = "flow"

    v_title = str(raw_visual.get("title") or slide_title).strip()[:60]
    v_items = []
    raw_items = raw_visual.get("items")
    if isinstance(raw_items, list):
        for node in raw_items:
            if isinstance(node, dict):
                label = str(node.get("label") or "").strip()
                detail = str(node.get("detail") or "").strip()
                if label:
                    v_items.append({"label": label[:40], "detail": detail[:85]})
            elif isinstance(node, str) and node.strip():
                v_items.append({"label": node.strip()[:40], "detail": ""})

    if len(v_items) < 2:
        v_items = [
            {
                "label": (p["heading"] or f"Point {idx + 1}")[:40],
                "detail": p["detail"][:85],
            }
            for idx, p in enumerate(points[:4])
        ]

    return {
        "type": v_type,
        "title": v_title or "Visual Overview",
        "items": v_items[:5],
    }


def validate_ppt_response(raw_text: str, fallback_topic: str) -> dict:
    """Parse and validate Gemini JSON presentation outline."""
    json_str = _extract_json_text(raw_text)
    if not json_str:
        raise GeminiServiceError("AI returned an empty presentation response.", status_code=502)

    try:
        parsed = json.loads(json_str)
    except json.JSONDecodeError as exc:
        raise GeminiServiceError(
            f"AI returned malformed PPT JSON: {exc.msg}.",
            status_code=502,
        ) from exc

    if not isinstance(parsed, dict):
        raise GeminiServiceError("AI PPT response must be a JSON object.", status_code=502)

    deck_title = str(parsed.get("deck_title") or fallback_topic).strip() or fallback_topic
    subtitle = str(parsed.get("subtitle") or "AI-Generated Academic Presentation").strip()
    raw_slides = parsed.get("slides")

    if not isinstance(raw_slides, list) or len(raw_slides) == 0:
        raise GeminiServiceError("AI PPT response did not contain any slides.", status_code=502)

    cleaned_slides = []
    for item in raw_slides:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        section = str(item.get("section") or "Topic").strip()
        summary = str(item.get("summary") or "").strip()
        takeaway = str(item.get("takeaway") or "").strip()
        points = _normalize_slide_points(item)

        if not title or not points:
            continue

        visual = _normalize_slide_visual(item, title, points)
        cleaned_slides.append({
            "title": title[:100],
            "section": section[:40] or "Topic",
            "summary": summary[:220],
            "points": points,
            "bullets": [
                f"{p['heading']}: {p['detail']}" if p["heading"] else p["detail"]
                for p in points
            ],
            "takeaway": takeaway[:200],
            "visual": visual,
        })

    if not cleaned_slides:
        raise GeminiServiceError(
            "AI response did not include any valid slides with explanations.",
            status_code=502,
        )

    return {
        "deck_title": deck_title[:120],
        "subtitle": subtitle[:160],
        "slides": cleaned_slides,
    }


def generate_ppt_outline(
    topic: str,
    content: str = "",
    num_slides: int = 6,
) -> dict:
    """Generate a structured, richly explained presentation outline with visual diagrams using Google Gemini."""
    client = _get_client()
    model_name = _get_model_name()

    content_slides_target = max(3, num_slides - 1)  # Title slide is rendered separately
    source_block = (
        f"\nBase the slides on this educational content:\n\"\"\"\n{content[:10000]}\n\"\"\"\n"
        if content.strip()
        else "\nProvide accurate, textbook-grade academic explanations for this topic.\n"
    )

    prompt = f"""You are an expert university professor designing an instructional lecture deck that genuinely teaches the topic.
Topic: "{topic}"
Target number of content slides (excluding the title slide): {content_slides_target}.
{source_block}
Structure the deck logically across the content slides to cover:
1. Introduction & intuition (why this topic matters and what problem it solves)
2. Core architecture / mechanism (how it works step by step)
3. Important concepts, mathematical intuition, or key terms explained clearly
4. Concrete worked example or real-world case study with specific details
5. Summary, best practices, and key takeaways

Do NOT write vague 6-word fragments. Each slide MUST clearly explain the concept so a student reading the slide understands *what* it is, *how* it works, and *why* it matters.
For EVERY slide, also design a topic-specific visual diagram ("visual") that will be rendered as an illustration next to the text.

Return ONLY valid JSON matching this schema:
{{
  "deck_title": "Clear Presentation Title",
  "subtitle": "Descriptive subtitle explaining scope",
  "slides": [
    {{
      "section": "Introduction | Core Concepts | Architecture | Worked Example | Summary",
      "title": "Descriptive Slide Title",
      "summary": "1-2 clear sentences introducing the core idea of this slide.",
      "points": [
        {{
          "heading": "Key Concept Name",
          "detail": "Clear 1-2 sentence explanation (20-35 words) teaching the mechanism, formula intuition, or concrete detail."
        }}
      ],
      "takeaway": "One concise key insight or concrete example summary.",
      "visual": {{
        "type": "flow | layers | concept_map | comparison",
        "title": "Diagram Title",
        "items": [
          {{
            "label": "Short Node/Step Label",
            "detail": "Brief 4-8 word descriptor"
          }}
        ]
      }}
    }}
  ]
}}"""

    try:
        response = client.models.generate_content(
            model=model_name,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.4,
            ),
        )
    except Exception as exc:
        err_msg = str(exc)
        status = 429 if "429" in err_msg or "quota" in err_msg.lower() else 502
        raise GeminiServiceError(
            f"Gemini API request failed: {err_msg}",
            status_code=status,
        ) from exc

    outline = validate_ppt_response(response.text or "", topic)
    outline["slides"] = outline["slides"][:content_slides_target]
    return outline


def answer_academic_doubt(
    question: str,
    history: list[dict] | None = None,
) -> str:
    """Answer an academic student doubt with conversation context using Google Gemini."""
    cleaned_question = (question or "").strip()
    if not cleaned_question:
        raise GeminiServiceError("Please enter a question before asking.", status_code=400)

    client = _get_client()
    model_name = _get_model_name()

    system_prompt = (
        "You are an approachable, clear academic tutor helping a student understand concepts. "
        "For every question, provide:\n"
        "1. A simple, intuitive explanation in plain language.\n"
        "2. A step-by-step walkthrough or derivation whenever problem-solving is involved.\n"
        "3. One or two concrete, relatable examples.\n"
        "4. Brief definitions of any technical or difficult terms you introduce.\n"
        "Use previous conversation turns to handle follow-up questions naturally."
    )

    contents = []
    for turn in (history or [])[-16:]:
        role = "model" if turn.get("role") == "assistant" else "user"
        text = str(turn.get("content") or "").strip()
        if text:
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=text)],
                )
            )

    contents.append(
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=cleaned_question)],
        )
    )

    try:
        response = client.models.generate_content(
            model=model_name,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=0.5,
            ),
        )
    except Exception as exc:
        err_msg = str(exc)
        status = 429 if "429" in err_msg or "quota" in err_msg.lower() else 502
        raise GeminiServiceError(
            f"Gemini API request failed: {err_msg}",
            status_code=status,
        ) from exc

    answer = (response.text or "").strip()
    if not answer:
        raise GeminiServiceError("AI returned an empty answer. Please try rephrasing.", status_code=502)

    return answer
