import os
import json
import logging
import tempfile
from pathlib import Path
from datetime import datetime

import litellm
from dotenv import load_dotenv
from pdfminer.high_level import extract_text

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables from .env file
load_dotenv()

class LLMDocumentParser:
    """
    Document parser that uses LLMs (via litellm) to extract information from documents.
    Supports multiple LLM providers including OpenAI, Anthropic, Google, Ollama, and VLLM.
    """
    
    def __init__(self):
        """Initialize the LLM parser with configuration from environment variables"""
        # Get provider and model from environment variables
        self.provider = os.getenv("DEFAULT_LLM_PROVIDER", "openai")
        self.model_name = os.getenv("DEFAULT_MODEL_NAME", "gpt-4o")
        
        # Configure the model based on the provider
        if self.provider == "openai":
            self.model = f"openai/{self.model_name}"
            if not os.getenv("OPENAI_API_KEY"):
                logger.warning("OPENAI_API_KEY not found in environment variables")
        elif self.provider == "anthropic":
            self.model = f"anthropic/{self.model_name or 'claude-3-opus-20240229'}"
            if not os.getenv("ANTHROPIC_API_KEY"):
                logger.warning("ANTHROPIC_API_KEY not found in environment variables")
        elif self.provider == "google":
            self.model = f"google/{self.model_name or 'gemini-1.5-pro'}"
            if not os.getenv("GOOGLE_API_KEY"):
                logger.warning("GOOGLE_API_KEY not found in environment variables")
        elif self.provider == "ollama":
            self.model = f"ollama/{self.model_name or 'llama3:70b'}"
            base_url = os.getenv("OLLAMA_API_BASE", "http://localhost:11434")
            os.environ["OLLAMA_API_BASE"] = base_url
        elif self.provider == "vllm":
            # VLLM requires a different setup
            self.model = f"vllm/{self.model_name or 'meta-llama/Llama-2-70b-chat-hf'}"
            base_url = os.getenv("VLLM_API_BASE", "http://localhost:8000/v1")
            os.environ["VLLM_API_BASE"] = base_url
        else:
            # Default to OpenAI if provider is not recognized
            logger.warning(f"Unrecognized provider: {self.provider}  # Options: openai, anthropic, google, ollama, vllm, defaulting to OpenAI")
            self.provider = "openai"
            self.model = "openai/gpt-4o"
            
        logger.info(f"Using LLM provider: {self.provider}, model: {self.model}  # Change to the model of your choice")
    
    def extract_text_from_document(self, file_path, file_extension=None):
        """
        Extract text from a document file based on its extension
        
        Args:
            file_path: Path to the document file
            file_extension: Optional file extension override
            
        Returns:
            str: Extracted text from the document
        """
        try:
            # If file_extension is not provided, get it from the file path
            if not file_extension:
                file_extension = os.path.splitext(file_path)[1].lower()
            
            # Extract text based on file extension
            if file_extension in ['.pdf']:
                # PDF extraction using pdfminer.six
                text = extract_text(file_path)
            elif file_extension in ['.txt']:
                # Plain text files
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    text = f.read()
            elif file_extension in ['.doc', '.docx']:
                # Word documents using python-docx
                try:
                    import docx
                    doc = docx.Document(file_path)
                    text = '\n\n'.join([para.text for para in doc.paragraphs])
                except ImportError:
                    logger.error("python-docx not installed. Cannot extract text from Word documents.")
                    return "ERROR: python-docx not installed. Cannot extract text from Word documents."
            elif file_extension in ['.ppt', '.pptx']:
                # PowerPoint presentations using python-pptx
                try:
                    from pptx import Presentation
                    presentation = Presentation(file_path)
                    text = ""
                    for slide in presentation.slides:
                        for shape in slide.shapes:
                            if hasattr(shape, "text"):
                                text += shape.text + "\n\n"
                except ImportError:
                    logger.error("python-pptx not installed. Cannot extract text from PowerPoint presentations.")
                    return "ERROR: python-pptx not installed. Cannot extract text from PowerPoint presentations."
            else:
                # Unsupported file type
                logger.error(f"Unsupported file type: {file_extension}")
                return f"ERROR: Unsupported file type: {file_extension}"
            
            return text
        except Exception as e:
            logger.error(f"Error extracting text from document: {e}")
            return f"ERROR: {str(e)}"
    
    def parse_document(self, document_text):
        """
        Parse document text using LLM to extract structured information
        
        Args:
            document_text: Text content of the document
            
        Returns:
            dict: Structured information extracted from the document
        """
        # Define the system prompt with instructions for parsing
        system_prompt = """
        You are an AI assistant specialized in parsing documents and extracting metadata. Extract the following information:
        
        1. Title: The document's title
        2. Authors: List of authors (as an array of strings)
        3. Abstract: A short abstract or summary of the document
        4. Keywords: Key terms and concepts (as an array of strings)
        5. Publication Date: In YYYY-MM-DD format if available, or just the year
        6. Publication Venue: The venue where it was published (must be one of: conference, journal, news_article, report, book, other)
        7. Document Type: The type of document (must be one of: report, presentation, specification, contract, manual, publication, other)
        8. DOI: Digital Object Identifier if available
        9. URL: Any URLs mentioned in the document
        10. Project Name: Any project names mentioned in the document
        11. Task Name: Any specific tasks mentioned in the document
        
        Also generate the following from your analysis:
        
        12. Summary: A comprehensive summary of the document (250-300 words)
        13. Key Points: Main points of the document (as an array of strings)
        14. Takeaways: Important conclusions or takeaways (as an array of strings)
        
        Return the information in a structured JSON format with keys matching the items above.
        If certain information is not found in the document, include the key with an empty string or empty array value.
        Only include the JSON output with no other text.
        """
        
        # Truncate document text if it's too long (to stay within token limits)
        max_doc_length = 15000
        if len(document_text) > max_doc_length:
            truncated_text = document_text[:max_doc_length] + "...\n[Document truncated due to length]"
            logger.warning(f"Document text truncated from {len(document_text)} to {len(truncated_text)} characters")
            document_text = truncated_text
        
        # Define the user message with the document text
        user_message = f"Parse the following document and extract metadata:\n\n{document_text}"
        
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
                required_fields = [
                    "title", "authors", "abstract", "keywords", 
                    "publication_date", "publication_venue", "document_type", 
                    "doi", "url", "project_name", "task_name",
                    "summary", "key_points", "takeaways"
                ]
                
                for field in required_fields:
                    if field not in parsed_data:
                        if field in ["authors", "keywords", "key_points", "takeaways"]:
                            parsed_data[field] = []
                        else:
                            parsed_data[field] = ""
                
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
            "title": "",
            "authors": [],
            "abstract": "",
            "keywords": [],
            "publication_date": "",
            "publication_venue": "",
            "document_type": "other",
            "doi": "",
            "url": "",
            "project_name": "",
            "task_name": "",
            "summary": "",
            "key_points": [],
            "takeaways": []
        }


def process_document_with_llm(file_path, file_extension=None):
    """
    Process a document using LLM and return extracted information
    
    Args:
        file_path: Path to the document file
        file_extension: Optional file extension override
    
    Returns:
        dict: Extracted information from the document
    """
    parser = LLMDocumentParser()
    document_text = parser.extract_text_from_document(file_path, file_extension)
    
    if not document_text or document_text.startswith("ERROR:"):
        logger.error(f"Failed to extract text from document: {document_text}")
        return None
        
    return parser.parse_document(document_text)
