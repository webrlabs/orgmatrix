import os
import json
import logging
import tempfile
from pathlib import Path

import litellm
from dotenv import load_dotenv
from pdfminer.high_level import extract_text

from .models import Person

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables from .env file
load_dotenv()

class LLMResumeParser:
    """
    Enhanced resume parser that uses LLMs (via litellm) to extract information from resumes.
    Supports multiple LLM providers including OpenAI, Anthropic, Google, Ollama, and VLLM.
    """
    
    def __init__(self):
        """Initialize the LLM parser with configuration from environment variables"""
        # Get provider and model from environment variables
        self.provider = os.getenv("DEFAULT_LLM_PROVIDER", "openai")
        self.model_name = os.getenv("DEFAULT_MODEL_NAME", "gpt-4o")
        
        # Configure the model based on the provider
        if self.provider == "openai":
            self.model = f"gpt-4o"
            if not os.getenv("OPENAI_API_KEY"):
                logger.warning("OPENAI_API_KEY not found in environment variables")
        elif self.provider == "anthropic":
            self.model = "claude-3-opus-20240229"
            if not os.getenv("ANTHROPIC_API_KEY"):
                logger.warning("ANTHROPIC_API_KEY not found in environment variables")
        elif self.provider == "google":
            self.model = "gemini-1.5-pro"
            if not os.getenv("GOOGLE_API_KEY"):
                logger.warning("GOOGLE_API_KEY not found in environment variables")
        elif self.provider == "ollama":
            self.model = "llama3:70b"
            base_url = os.getenv("OLLAMA_API_BASE", "http://localhost:11434")
            os.environ["OLLAMA_API_BASE"] = base_url
        elif self.provider == "vllm":
            # VLLM requires a different setup
            self.model = os.getenv("VLLM_MODEL", "meta-llama/Llama-2-70b-chat-hf")
            base_url = os.getenv("VLLM_API_BASE", "http://localhost:8000/v1")
            os.environ["VLLM_API_BASE"] = base_url
        else:
            # Default to OpenAI if provider is not recognized
            logger.warning(f"Unrecognized provider: {self.provider}, defaulting to OpenAI")
            self.provider = "openai"
            self.model = "gpt-4o"
        
        # Override the model name if specified in environment
        if self.model_name:
            self.model = self.model_name
            
        logger.info(f"Using LLM provider: {self.provider}, model: {self.model}")
    
    def extract_text_from_pdf(self, pdf_path):
        """Extract text from a PDF file using pdfminer.six"""
        try:
            text = extract_text(pdf_path)
            return text
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            return None
    
    def parse_resume(self, resume_text):
        """
        Parse resume text using LLM to extract structured information
        """
        # Define the system prompt with instructions for parsing
        system_prompt = """
        You are an AI assistant specialized in parsing resumes. Extract the following information:
        
        1. Full name
        2. Email address
        3. Skills (as a list of strings)
        4. Education history (as formatted text)
        5. Work experience (as formatted text)
        
        Return the information in a structured JSON format with keys: 
        "name", "email", "skills", "education", "experience"
        
        For skills, identify technical skills, soft skills, languages, tools, and technologies.
        Only include the JSON output, no other text.
        """
        
        # Define the user message with the resume text
        user_message = f"Parse the following resume:\n\n{resume_text}"
        
        try:
            # Make the API call to the LLM provider
            response = litellm.completion(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.1,  # Low temperature for consistency
                max_tokens=2000,  # Ensure enough tokens for full response
                response_format={"type": "json_object"}  # Request JSON response
            )
            
            # Extract the generated content
            generated_content = response.choices[0].message.content
            logger.debug(f"LLM response: {generated_content}")
            
            # Parse the JSON response
            try:
                parsed_data = json.loads(generated_content)
                # Ensure all required fields are present
                for field in ["name", "email", "skills", "education", "experience"]:
                    if field not in parsed_data:
                        parsed_data[field] = "" if field != "skills" else []
                
                return parsed_data
            except json.JSONDecodeError as e:
                logger.error(f"Error parsing JSON response: {e}")
                logger.error(f"Raw response: {generated_content}")
                return self._create_default_response()
                
        except Exception as e:
            logger.error(f"Error calling LLM API: {e}")
            return self._create_default_response()
    
    def _create_default_response(self):
        """Create a default response when parsing fails"""
        return {
            "name": "Unknown Name",
            "email": "",
            "skills": [],
            "education": "",
            "experience": ""
        }

def process_resume_with_llm(file_path):
    """
    Process a resume using LLM and return extracted information
    """
    parser = LLMResumeParser()
    resume_text = parser.extract_text_from_pdf(file_path)
    
    if not resume_text:
        logger.error("Failed to extract text from PDF")
        return None
        
    return parser.parse_resume(resume_text)

def create_person_from_resume_llm(file_path, resume_file):
    """
    Create a Person object from a parsed resume using LLM
    """
    try:
        resume_data = process_resume_with_llm(file_path)
        if not resume_data:
            logger.error("Failed to parse resume with LLM")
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
        logger.error(f"Error creating person from resume using LLM: {e}")
        return None
