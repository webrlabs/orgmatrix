import re
import spacy
import logging
from io import StringIO
from pdfminer.high_level import extract_text
from pdfminer.layout import LAParams
from spacy.matcher import Matcher
from .models import Person

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
    logger.info("Loaded spaCy model: en_core_web_sm")
except OSError:
    logger.warning("Downloading spaCy model...")
    spacy.cli.download("en_core_web_sm")
    nlp = spacy.load("en_core_web_sm")
    logger.info("Downloaded and loaded spaCy model: en_core_web_sm")

class ResumeParser:
    """
    A class to parse resumes using spaCy NLP and extract structured information.
    """
    
    def __init__(self, resume_file_path=None, resume_text=None):
        """
        Initialize the parser with either a file path or text content
        """
        self.resume_file_path = resume_file_path
        self.resume_text = resume_text
        self.text = None
        self.nlp_doc = None
        self.sections = {}
        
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
        """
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
            
        # Process the text with spaCy
        self.nlp_doc = nlp(self.text)
        
        # Split into sections
        self.split_into_sections()
        
        # Extract information
        parsed_data = {
            'name': self.extract_name(),
            'email': self.extract_email(),
            'skills': self.extract_skills(),
            'education': self.extract_education(),
            'experience': self.extract_experience()
        }
        
        return parsed_data
        
    def split_into_sections(self):
        """
        Split the resume into sections based on common section headings
        """
        # Common section headers
        section_headers = [
            "education", "experience", "work experience", "employment", 
            "skills", "technical skills", "certifications", "projects",
            "publications", "awards", "languages", "interests", "summary", 
            "objective"
        ]
        
        # Create a regex pattern for section headers
        pattern = r"(?i)^(?:{})(?:\s|:)".format("|".join(section_headers))
        
        # Split text into lines
        lines = self.text.split("\n")
        
        current_section = "header"
        self.sections[current_section] = []
        
        # Assign each line to its respective section
        for line in lines:
            line = line.strip()
            if not line:
                continue
                
            # Check if line is a section header
            if re.search(pattern, line.lower()):
                # Extract section name (convert to lowercase and remove any trailing characters)
                section_name = re.sub(r'[^a-zA-Z\s]', '', line.lower()).strip()
                current_section = section_name
                self.sections[current_section] = []
            else:
                self.sections[current_section].append(line)
    
    def extract_name(self):
        """
        Extract the name from the resume
        Strategy: Look for PERSON entities in the first few sentences
        """
        # Look at the first few sentences for the person's name
        for sent in list(self.nlp_doc.sents)[:3]:
            for ent in sent.ents:
                if ent.label_ == "PERSON":
                    return ent.text
                    
        # If no name found, use the first line as a fallback
        if self.sections.get("header") and len(self.sections["header"]) > 0:
            return self.sections["header"][0]
            
        return "Unknown Name"
    
    def extract_email(self):
        """
        Extract email address using regex
        """
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, self.text)
        if emails:
            return emails[0]
        return ""
        
    def extract_skills(self):
        """
        Extract skills from the skills section or throughout the document
        """
        skills = []
        
        # Extract skills from the skills section if it exists
        for section_name in self.sections:
            if "skill" in section_name.lower():
                skills_text = " ".join(self.sections[section_name])
                # Parse this text to extract individual skills
                skills = self._extract_skills_from_text(skills_text)
                break
                
        # If no skills section found, extract skills throughout the document
        if not skills:
            skills = self._extract_skills_from_text(self.text)
            
        return skills
        
    def _extract_skills_from_text(self, text):
        """
        Helper method to extract skills from text
        This is a simplified approach - a production system would use
        a comprehensive skills taxonomy or ML model
        """
        # Common technical skills for demonstration purposes
        common_skills = [
            "python", "java", "javascript", "c++", "c#", "php", "html", "css",
            "sql", "react", "angular", "vue", "node.js", "django", "flask",
            "spring", "machine learning", "deep learning", "data analysis",
            "data science", "aws", "azure", "gcp", "docker", "kubernetes",
            "git", "agile", "scrum", "leadership", "project management"
        ]
        
        found_skills = []
        doc = nlp(text.lower())
        
        # Look for skills in the text
        for skill in common_skills:
            if skill in doc.text.lower():
                found_skills.append(skill)
                
        return found_skills
        
    def extract_education(self):
        """
        Extract education information
        """
        education_text = ""
        
        # Check for education section
        for section_name in self.sections:
            if "education" in section_name.lower():
                education_text = "\n".join(self.sections[section_name])
                break
                
        return education_text
        
    def extract_experience(self):
        """
        Extract work experience information
        """
        experience_text = ""
        
        # Check for experience related sections
        for section_name in self.sections:
            if any(x in section_name.lower() for x in ["experience", "employment", "work"]):
                experience_text = "\n".join(self.sections[section_name])
                break
                
        return experience_text

def process_resume(file_path):
    """
    Process a resume and return extracted information
    """
    parser = ResumeParser(resume_file_path=file_path)
    return parser.parse()

def create_person_from_resume(file_path, resume_file):
    """
    Create a Person object from a parsed resume
    """
    try:
        resume_data = process_resume(file_path)
        if not resume_data:
            logger.error("Failed to parse resume")
            return None
            
        # Create or update person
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
