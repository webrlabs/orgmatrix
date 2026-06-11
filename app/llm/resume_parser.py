"""
LLM-only resume parsing.

Extracts structured profile information (name, email, skills, education,
experience) from a PDF/DOCX/TXT resume using the configured LLM provider.

This module only *extracts* data and returns a dict — it does not create or
persist any Person. The caller (the upload view) decides how to apply it.
"""

import json
import logging

import litellm

from .provider import get_llm_provider
from .document_parser import LLMDocumentParser

logger = logging.getLogger(__name__)

# Let litellm drop provider-unsupported params (e.g. a `temperature` some
# reasoning models reject) instead of raising.
litellm.drop_params = True

RESUME_FIELDS = ("name", "email", "skills", "education", "experience")


class ResumeParseError(Exception):
    """Raised when a resume cannot be parsed (no text, LLM error, or bad output)."""


class LLMResumeParser:
    """Extracts structured information from a resume using the configured LLM."""

    def __init__(self):
        self.provider, self.model = get_llm_provider()
        # Reused only for its multi-format text extraction (pdf/docx/txt) — no
        # LLM call happens during construction.
        self._doc_parser = LLMDocumentParser()

    def extract_text(self, file_path, file_extension=None):
        """Extract plain text from a PDF / DOCX / TXT resume."""
        text = self._doc_parser.extract_text_from_document(file_path, file_extension)
        if not text or not text.strip() or str(text).startswith("ERROR:"):
            raise ResumeParseError(
                text if (text and str(text).startswith("ERROR:"))
                else "No readable text could be extracted from the file."
            )
        return text

    def parse_resume(self, resume_text):
        """Send resume text to the LLM and return a dict of extracted fields."""
        system_prompt = (
            "You are an assistant that extracts structured data from resumes. "
            "Return ONLY a JSON object with these keys: "
            '"name" (string), "email" (string), "skills" (array of strings), '
            '"education" (string), "experience" (string). '
            "For skills, include technical skills, tools, technologies, spoken/"
            "programming languages, and notable soft skills. If a field is not "
            "present in the resume, use an empty string (or an empty array for "
            "skills). Do not invent information."
        )
        try:
            response = litellm.completion(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Resume:\n\n{resume_text}"},
                ],
                temperature=0.1,
                max_completion_tokens=2000,
                response_format={"type": "json_object"},
            )
        except Exception as e:
            logger.error(f"LLM call failed during resume parsing: {e}")
            raise ResumeParseError(f"The AI service could not be reached ({e}).")

        try:
            content = response.choices[0].message.content
            data = json.loads(content)
        except (json.JSONDecodeError, TypeError, AttributeError, IndexError) as e:
            logger.error(f"Resume parse: unreadable LLM response: {e}")
            raise ResumeParseError("The AI returned a response that could not be read.")

        # Normalize to the expected shape.
        result = {f: data.get(f, [] if f == "skills" else "") for f in RESUME_FIELDS}
        if isinstance(result["skills"], str):
            result["skills"] = [s.strip() for s in result["skills"].split(",") if s.strip()]
        elif not isinstance(result["skills"], list):
            result["skills"] = []
        for f in ("name", "email", "education", "experience"):
            if not isinstance(result[f], str):
                result[f] = "" if result[f] is None else str(result[f])
        return result


def extract_resume_data(file_path, file_extension=None):
    """
    Extract structured data from a resume file using the LLM.

    Returns a dict with keys: name, email, skills (list), education, experience.
    Raises ResumeParseError if no text can be extracted, the LLM call fails, or
    the response is unreadable.
    """
    parser = LLMResumeParser()
    text = parser.extract_text(file_path, file_extension)
    return parser.parse_resume(text)
