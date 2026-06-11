import os
import json
import logging
from typing import List, Optional, Literal

import litellm
from pdfminer.high_level import extract_text
from pydantic import BaseModel, Field, ValidationError

# Let litellm drop provider-unsupported params instead of raising.
litellm.drop_params = True

from ..llm.provider import get_llm_provider
from ..llm.prompts import DOCUMENT_PARSER_PROMPT

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Define the Pydantic model for the expected document metadata structure
class DocumentMetadata(BaseModel):
    title: str = Field(description="The document's title")
    authors: List[str] = Field(default_factory=list, description="List of authors")
    abstract: str = Field(description="A short abstract or summary of the document")
    keywords: List[str] = Field(default_factory=list, description="Key terms and concepts")
    publication_date: Optional[str] = Field(default=None, description="In YYYY-MM-DD format if available, or just the year")
    publication_venue: Optional[Literal['conference', 'journal', 'news_article', 'report', 'book', 'other']] = Field(default=None, description="The venue where it was published")
    document_type: Optional[Literal['report', 'presentation', 'specification', 'contract', 'manual', 'publication', 'other']] = Field(default=None, description="The type of document")
    doi: Optional[str] = Field(default=None, description="Digital Object Identifier if available")
    url: Optional[str] = Field(default=None, description="Any URLs mentioned in the document")
    project_name: Optional[str] = Field(default=None, description="Any project names mentioned in the document")
    task_name: Optional[str] = Field(default=None, description="Any specific tasks mentioned in the document")
    summary: str = Field(description="A comprehensive summary of the document (250-300 words)")
    key_points: List[str] = Field(default_factory=list, description="Main points of the document")
    takeaways: List[str] = Field(default_factory=list, description="Important conclusions or takeaways")


class LLMDocumentParser:
    """
    Document parser that uses LLMs (via litellm) to extract information from documents.
    Supports multiple LLM providers including OpenAI, Anthropic, Google, Ollama, and VLLM.
    """
    
    def __init__(self):
        """Initialize the LLM parser with configuration from environment variables"""
        # Get provider and model from environment variables
        self.provider, self.model = get_llm_provider()
    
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
            dict: Structured information extracted from the document, conforming to the DocumentMetadata model.
        """
        # Define the system prompt instructing the LLM to use the provided JSON schema
        system_prompt = """
        You are an AI assistant specialized in parsing documents and extracting metadata.
        Analyze the provided document text and extract the relevant information according to the JSON schema provided in the 'response_format' parameter.
        Generate a comprehensive summary (250-300 words), key points, and takeaways based on the document content.
        Ensure your response strictly adheres to the JSON schema. Only include the JSON output with no other text.
        If certain information is not found, use the default values specified in the schema (e.g., empty strings, empty lists, or null where appropriate).
        """

        # Truncate document text if it's too long (to stay within token limits)
        # Consider adjusting this based on the model's context window
        max_doc_length = 15000 
        if len(document_text) > max_doc_length:
            truncated_text = document_text[:max_doc_length] + "...\n[Document truncated due to length]"
            logger.warning(f"Document text truncated from {len(document_text)} to {len(truncated_text)} characters")
            document_text = truncated_text
        
        # Define the user message with the document text
        user_message = DOCUMENT_PARSER_PROMPT.format(document_text=document_text)
        
        try:
            # Make the API call to the LLM provider
            response = litellm.completion(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                temperature=0.1,  # Low temperature for structured output
                max_completion_tokens=2000,  # newer OpenAI models reject `max_tokens`
                # Use the Pydantic model to generate the JSON schema for the response format
                response_format=DocumentMetadata
            )

            # Extract the generated content
            generated_content = response.choices[0].message.content
            logger.debug(f"LLM raw response: {generated_content}")

            # Parse and validate the JSON response using the Pydantic model
            try:
                parsed_data = DocumentMetadata.model_validate_json(generated_content)
                # Return the validated data as a dictionary
                return parsed_data.model_dump()
            except ValidationError as e:
                logger.error(f"Pydantic validation error parsing LLM response: {e}")
                logger.error(f"Raw response content: {generated_content}")
                # Return default values upon validation failure
                return DocumentMetadata().model_dump()
            except json.JSONDecodeError as e:
                logger.error(f"JSON decoding error parsing LLM response: {e}")
                logger.error(f"Raw response content: {generated_content}")
                # Return default values upon JSON decoding failure
                return DocumentMetadata().model_dump()

        except Exception as e:
            logger.error(f"Error calling LLM API: {e}")
            # Return default values upon API call failure
            return DocumentMetadata().model_dump()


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
    results = parser.parse_document(document_text)
    print(json.dumps(results, indent=2))  # For debugging purposes
    return results
