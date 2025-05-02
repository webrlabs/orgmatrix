import re
import logging
from io import StringIO
from pdfminer.high_level import extract_text
from pdfminer.layout import LAParams
# import spacy  # Temporarily disabled
# from spacy.matcher import Matcher  # Temporarily disabled
from .models import Person
from .llm.resume_parser import create_person_from_resume_llm  # Import LLM parser as fallback

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# SpaCy loading disabled
# try:
#     nlp = spacy.load("en_core_web_sm")
#     logger.info("Loaded spaCy model: en_core_web_sm")
# except OSError:
#     logger.warning("Downloading spaCy model...")
#     spacy.cli.download("en_core_web_sm")
#     nlp = spacy.load("en_core_web_sm")
#     logger.info("Downloaded and loaded spaCy model: en_core_web_sm")

# Disabled Resume Parser class - replaced with a simpler version that logs a warning
class ResumeParser:
    """
    A placeholder class that replaces the spaCy-based resume parser.
    SpaCy functionality has been temporarily disabled.
    """
    
    def __init__(self, resume_file_path=None, resume_text=None):
        """
        Initialize the parser with either a file path or text content
        """
        self.resume_file_path = resume_file_path
        self.resume_text = resume_text
        self.text = None
        logger.warning("SpaCy-based resume parser is temporarily disabled")
        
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
        Main method to parse the resume and extract information
        Now returns a minimal data structure
        """
        logger.warning("Using minimal resume parser - spaCy is disabled")
        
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
        
        # Extract basic information without spaCy
        email = self.extract_email()
        
        # Return minimal parsed data
        parsed_data = {
            'name': "Unknown Name",  # Cannot extract name reliably without NLP
            'email': email,
            'skills': [],  # Cannot extract skills reliably without NLP
            'education': "",  # Cannot extract education reliably without NLP
            'experience': ""  # Cannot extract experience reliably without NLP
        }
        
        return parsed_data
    
    def extract_email(self):
        """
        Extract email address using regex (this still works without spaCy)
        """
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, self.text)
        if emails:
            return emails[0]
        return ""

def process_resume(file_path):
    """
    Process a resume and return extracted information
    This function now logs a warning and redirects to the LLM parser
    """
    logger.warning("SpaCy resume parser is disabled - minimal parsing only")
    parser = ResumeParser(resume_file_path=file_path)
    return parser.parse()

def create_person_from_resume(file_path, resume_file):
    """
    Create a Person object from a parsed resume
    This function now redirects to the LLM parser if available,
    otherwise uses the minimal parser
    """
    try:
        # Redirect to LLM parser instead
        logger.info("Redirecting to LLM resume parser as spaCy is disabled")
        
        # Try to use the LLM parser first
        try:
            # Call the LLM parser
            return create_person_from_resume_llm(file_path, resume_file)
        except Exception as llm_error:
            # If LLM parser fails, fall back to minimal parsing
            logger.error(f"LLM parser failed, using minimal parser: {llm_error}")
            resume_data = process_resume(file_path)
            
            if not resume_data:
                logger.error("Failed to parse resume")
                return None
                
            # Create or update person with minimal data
            person, created = Person.objects.update_or_create(
                email=resume_data.get('email', ''),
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
