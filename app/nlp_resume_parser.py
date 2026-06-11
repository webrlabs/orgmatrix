import re
import logging
from pdfminer.high_level import extract_text
from .models import Person
from .llm.resume_parser import create_person_from_resume_llm  # LLM parser is the primary path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Common resume section headers, grouped by the field they map to. Used by the
# heuristic (non-LLM) fallback parser to carve the document into sections.
_SECTION_ALIASES = {
    'skills': ['skills', 'technical skills', 'core competencies', 'competencies',
               'areas of expertise', 'technologies', 'proficiencies'],
    'education': ['education', 'academic background', 'academic qualifications',
                  'qualifications', 'educational background'],
    'experience': ['experience', 'work experience', 'professional experience',
                   'employment history', 'work history', 'employment',
                   'professional background', 'career history'],
}

# Any header-like token, so we know where one section ends and the next begins.
_ALL_HEADERS = {alias for aliases in _SECTION_ALIASES.values() for alias in aliases}
_ALL_HEADERS |= {'summary', 'objective', 'profile', 'contact', 'projects',
                 'certifications', 'awards', 'publications', 'references',
                 'languages', 'interests'}

_EMAIL_PATTERN = re.compile(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b')


class ResumeParser:
    """
    Lightweight heuristic resume parser used as a last-resort fallback when the
    LLM parser is unavailable. It extracts the email via regex and makes a
    best-effort attempt at the candidate's name, skills, education, and
    experience using simple text heuristics (no spaCy / NLP model required).

    The LLM parser remains the primary path; this exists so the feature
    degrades gracefully without an API key rather than returning nothing.
    """

    def __init__(self, resume_file_path=None, resume_text=None):
        """
        Initialize the parser with either a file path or text content
        """
        self.resume_file_path = resume_file_path
        self.resume_text = resume_text
        self.text = None

    def extract_text_from_pdf(self):
        """
        Extract text from a PDF file using pdfminer.six
        """
        try:
            self.text = extract_text(self.resume_file_path)
            return self.text
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            return None

    def parse(self):
        """
        Main method to parse the resume and extract information using heuristics.
        """
        logger.info("Using heuristic (non-LLM) resume parser")

        if self.resume_text:
            self.text = self.resume_text
        elif self.resume_file_path:
            self.text = self.extract_text_from_pdf()
        else:
            logger.error("No resume text or file provided")
            return None

        if not self.text:
            logger.error("Failed to extract text")
            return None

        sections = self._split_sections()

        parsed_data = {
            'name': self.extract_name(),
            'email': self.extract_email(),
            'skills': self.extract_skills(sections.get('skills', '')),
            'education': sections.get('education', '').strip(),
            'experience': sections.get('experience', '').strip(),
        }

        return parsed_data

    def extract_email(self):
        """
        Extract the first email address using regex.
        """
        if not self.text:
            return ""
        match = _EMAIL_PATTERN.search(self.text)
        return match.group(0) if match else ""

    def extract_name(self):
        """
        Best-effort name extraction.

        Resumes almost always lead with the candidate's name. We scan the first
        handful of non-empty lines for the first one that looks like a name:
        2-4 mostly-alphabetic, title-cased words, with no digits, '@', or known
        section-header keywords. Falls back to the local part of the email, then
        to "Unknown Name".
        """
        if not self.text:
            return "Unknown Name"

        lines = [ln.strip() for ln in self.text.splitlines() if ln.strip()]
        for line in lines[:8]:
            if '@' in line or any(ch.isdigit() for ch in line):
                continue
            low = line.lower().strip(':').strip()
            if low in _ALL_HEADERS:
                continue
            # Reject lines that are clearly not names (too long, contain symbols
            # typical of headers/contact lines).
            if any(sym in line for sym in ('|', '•', '/', '\\', ',')):
                continue
            words = line.split()
            if not (2 <= len(words) <= 4):
                continue
            # Each word should be alphabetic-ish and look like a name part.
            if all(self._looks_like_name_word(w) for w in words):
                return ' '.join(words)

        # Fallback: derive a readable name from the email local part.
        email = self.extract_email()
        if email:
            local = email.split('@', 1)[0]
            tokens = re.split(r'[._\-0-9]+', local)
            tokens = [t for t in tokens if t]
            if tokens:
                return ' '.join(t.capitalize() for t in tokens)

        return "Unknown Name"

    @staticmethod
    def _looks_like_name_word(word):
        """A name word: alphabetic (allowing internal hyphen/apostrophe), and
        not all-lowercase (names are typically capitalized)."""
        core = word.replace('-', '').replace("'", '').replace('.', '')
        if not core.isalpha():
            return False
        return word[0].isupper()

    def extract_skills(self, skills_text):
        """
        Parse a skills section into a list. Handles bullet/comma/newline/semicolon
        separated lists. Returns an empty list if the section is absent.
        """
        if not skills_text:
            return []

        # Normalize common bullet characters and separators into commas.
        normalized = re.sub(r'[••●▪‣\*]', ',', skills_text)
        normalized = normalized.replace('\n', ',').replace(';', ',').replace('|', ',')

        skills = []
        seen = set()
        for raw in normalized.split(','):
            skill = raw.strip(' \t-:').strip()
            # Drop empties and overly long fragments (likely prose, not a skill).
            if not skill or len(skill) > 60:
                continue
            key = skill.lower()
            if key in seen:
                continue
            seen.add(key)
            skills.append(skill)

        return skills

    def _split_sections(self):
        """
        Split the resume text into sections keyed by canonical field name
        ('skills', 'education', 'experience'). A line is treated as a header
        when, after stripping, it matches a known section alias. Everything up
        to the next header is that section's body.
        """
        sections = {}
        if not self.text:
            return sections

        current_key = None
        buffer = []

        def flush():
            if current_key and buffer:
                # Append in case a section header appears more than once.
                existing = sections.get(current_key, '')
                sections[current_key] = (existing + '\n' + '\n'.join(buffer)).strip()

        for line in self.text.splitlines():
            header_key = self._match_header(line)
            if header_key is not None:
                flush()
                buffer = []
                # Only track sections we care about; others reset to "no section"
                # so their content does not bleed into the previous field.
                current_key = header_key if header_key in _SECTION_ALIASES else None
                continue
            if current_key:
                buffer.append(line.rstrip())

        flush()
        return sections

    @staticmethod
    def _match_header(line):
        """
        If a line is a section header, return its canonical key (one of the
        keys in _SECTION_ALIASES) or the raw header word for non-target headers.
        Returns None if the line is not a header.
        """
        stripped = line.strip().strip(':').strip().lower()
        if not stripped or len(stripped) > 40:
            return None
        for canonical, aliases in _SECTION_ALIASES.items():
            if stripped in aliases:
                return canonical
        if stripped in _ALL_HEADERS:
            return stripped  # known non-target header (acts as a boundary)
        return None


def process_resume(file_path):
    """
    Process a resume and return extracted information using the heuristic parser.
    """
    logger.info("Running heuristic resume parser (non-LLM fallback)")
    parser = ResumeParser(resume_file_path=file_path)
    return parser.parse()


def create_person_from_resume(file_path, resume_file):
    """
    Create a Person object from a parsed resume.

    The LLM parser is the primary path; if it fails (e.g. no API key) we fall
    back to the heuristic parser so a Person record is still created with as
    much information as we can reliably extract.
    """
    try:
        # Try the LLM parser first.
        logger.info("Attempting LLM resume parser (primary path)")
        try:
            person = create_person_from_resume_llm(file_path)
            if person is not None:
                return person
            logger.warning("LLM parser returned no person; using heuristic fallback")
        except Exception as llm_error:
            logger.error(f"LLM parser failed, using heuristic fallback: {llm_error}")

        # Heuristic fallback.
        resume_data = process_resume(file_path)

        if not resume_data:
            logger.error("Failed to parse resume")
            return None

        email = resume_data.get('email', '')
        if not email:
            # Without an email we cannot key the Person (email is unique/required).
            logger.error("Heuristic parser could not extract an email; cannot create Person")
            return None

        # Create or update person with heuristically-extracted data.
        person, created = Person.objects.update_or_create(
            email=email,
            defaults={
                'name': resume_data.get('name', 'Unknown'),
                'skills': resume_data.get('skills', []),
                'education': resume_data.get('education', ''),
                'experience': resume_data.get('experience', ''),
                'resume_file': resume_file
            }
        )

        return person

    except Exception as e:
        logger.error(f"Error creating person from resume: {e}")
        return None
