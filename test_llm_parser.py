#!/usr/bin/env python
"""
Test script for the LLM-enhanced resume parser.
This script allows testing the LLM parser configuration without running the full Django application.

Usage:
    python test_llm_parser.py path/to/resume.pdf

Make sure you have created a .env file with your API keys based on .env.example.
"""

import os
import sys
import json
import logging
import django

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'orgmatrix.settings')
django.setup()

# Import after Django setup
from app.llm.resume_parser import LLMResumeParser

def main():
    # Check if a file path is provided
    if len(sys.argv) < 2:
        print("Usage: python test_llm_parser.py path/to/resume.pdf")
        sys.exit(1)
    
    # Get the file path
    file_path = sys.argv[1]
    
    # Check if the file exists
    if not os.path.exists(file_path):
        logger.error(f"File not found: {file_path}")
        sys.exit(1)
    
    # Check if the file is a PDF
    if not file_path.lower().endswith('.pdf'):
        logger.error("Only PDF files are supported")
        sys.exit(1)
    
    logger.info(f"Processing resume: {file_path}")
    
    # Initialize the parser
    parser = LLMResumeParser()
    
    # Extract text from the PDF
    resume_text = parser.extract_text_from_pdf(file_path)
    if not resume_text:
        logger.error("Failed to extract text from the PDF")
        sys.exit(1)
    
    logger.info(f"Successfully extracted {len(resume_text)} characters of text")
    
    # Parse the resume
    logger.info("Parsing resume with LLM...")
    try:
        parsed_data = parser.parse_resume(resume_text)
        
        # Print the results
        print("\n---- PARSED RESUME DATA ----\n")
        print(f"Name: {parsed_data.get('name', 'Unknown')}")
        print(f"Email: {parsed_data.get('email', '')}")
        print("\nSkills:")
        for skill in parsed_data.get('skills', []):
            print(f"  - {skill}")
        
        print("\nEducation:")
        print(parsed_data.get('education', 'No education information found'))
        
        print("\nExperience:")
        print(parsed_data.get('experience', 'No experience information found'))
        
        # Save the results to a JSON file
        output_file = os.path.splitext(file_path)[0] + '_parsed.json'
        with open(output_file, 'w') as f:
            json.dump(parsed_data, f, indent=2)
        
        logger.info(f"Results saved to: {output_file}")
        
    except Exception as e:
        logger.error(f"Error parsing resume: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
