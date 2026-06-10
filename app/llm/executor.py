import os
import json
import logging
import re
from typing import Dict, Any, Optional, List, Union
import time

from .provider import get_llm_provider

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LLMExecutor:
    """
    Executor for running prompts through various LLM providers.
    This class handles the actual communication with the LLM provider,
    renders templates with context, and processes results.
    """
    
    def __init__(self):
        """Initialize the executor with the configured LLM provider"""
        self.provider_name, self.model_name = get_llm_provider()
        self._client = None
        
    @property
    def client(self):
        """Lazy-load the appropriate client for the configured provider"""
        if self._client is None:
            if self.provider_name == "openai":
                import openai
                self._client = openai.OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
            elif self.provider_name == "anthropic":
                import anthropic
                self._client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
            elif self.provider_name == "google":
                import google.generativeai as genai
                genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))
                self._client = genai
            elif self.provider_name == "ollama":
                import ollama
                self._client = ollama
            elif self.provider_name == "vllm":
                from openai import OpenAI
                self._client = OpenAI(
                    base_url=os.getenv("VLLM_API_BASE", "http://localhost:8000/v1"),
                    api_key="dummy"  # VLLM doesn't require a real API key
                )
        return self._client
    
    def render_prompt_with_context(self, prompt_template: str, context: Dict[str, Any]) -> str:
        """
        Render a prompt template with context variables.
        
        Args:
            prompt_template: The template string with placeholders in the format {{variable_name}}
            context: Dictionary of variables to insert into the template
            
        Returns:
            The rendered prompt with all variables replaced with their values
        """
        rendered_prompt = prompt_template
        
        # Find all variables in the template using regex
        variables = re.findall(r'{{(.*?)}}', prompt_template)
        
        # Replace each variable with its value from the context
        for var in variables:
            var_name = var.strip()
            var_path = var_name.split('.')
            
            # Navigate nested dictionaries using dot notation
            try:
                value = context
                for part in var_path:
                    if isinstance(value, dict) and part in value:
                        value = value[part]
                    elif hasattr(value, part):
                        value = getattr(value, part)
                    else:
                        value = f"[Variable '{var_name}' not found]"
                        break
                
                # Convert complex objects to string
                if not isinstance(value, (str, int, float, bool, type(None))):
                    if hasattr(value, '__str__'):
                        value = str(value)
                    else:
                        value = json.dumps(value) if isinstance(value, (dict, list)) else str(value)
                
                # Replace the variable in the template
                rendered_prompt = rendered_prompt.replace(f"{{{{{var_name}}}}}", str(value))
                
            except Exception as e:
                logger.error(f"Error rendering variable {var_name}: {str(e)}")
                rendered_prompt = rendered_prompt.replace(
                    f"{{{{{var_name}}}}}", f"[Error: {str(e)}]"
                )
        
        return rendered_prompt
    
    def execute_prompt(
        self, 
        prompt: str, 
        system_prompt: Optional[str] = None,
        max_tokens: int = 2000,
        temperature: float = 0.7,
        stream: bool = False
    ) -> Dict[str, Any]:
        """
        Execute a prompt with the LLM provider and return the response.
        
        Args:
            prompt: The prompt to send to the LLM
            system_prompt: Optional system prompt to guide the model's behavior
            max_tokens: Maximum number of tokens to generate
            temperature: Temperature parameter for controlling randomness
            stream: Whether to stream the response (not used in current implementation)
            
        Returns:
            Dictionary containing the response text, model name, and token count
        """
        start_time = time.time()
        response_text = ""
        token_count = 0
        
        try:
            if self.provider_name == "openai":
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": prompt})
                
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature
                )
                
                response_text = response.choices[0].message.content
                token_count = response.usage.total_tokens
                
            elif self.provider_name == "anthropic":
                message = self.client.messages.create(
                    model=self.model_name,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    system=system_prompt if system_prompt else None,
                    messages=[{"role": "user", "content": prompt}]
                )
                
                response_text = message.content[0].text
                token_count = message.usage.input_tokens + message.usage.output_tokens
                
            elif self.provider_name == "google":
                generation_config = {
                    "temperature": temperature,
                    "max_output_tokens": max_tokens,
                }
                
                model = self.client.GenerativeModel(
                    model_name=self.model_name,
                    generation_config=generation_config
                )
                
                chat = model.start_chat()
                if system_prompt:
                    chat.send_message(system_prompt)
                response = chat.send_message(prompt)
                
                response_text = response.text
                # Google doesn't provide token counts directly
                token_count = len(prompt.split()) + len(response_text.split())
                
            elif self.provider_name == "ollama":
                if system_prompt:
                    full_prompt = f"{system_prompt}\n\n{prompt}"
                else:
                    full_prompt = prompt
                    
                response = self.client.chat(
                    model=self.model_name,
                    messages=[{"role": "user", "content": full_prompt}],
                    options={"temperature": temperature}
                )
                
                response_text = response["message"]["content"]
                token_count = response.get("eval_count", 0)
                
            elif self.provider_name == "vllm":
                messages = []
                if system_prompt:
                    messages.append({"role": "system", "content": system_prompt})
                messages.append({"role": "user", "content": prompt})
                
                response = self.client.chat.completions.create(
                    model=self.model_name,
                    messages=messages,
                    max_tokens=max_tokens,
                    temperature=temperature
                )
                
                response_text = response.choices[0].message.content
                token_count = getattr(response, 'usage', {}).get('total_tokens', 0)
                
            else:
                logger.error(f"Unsupported provider: {self.provider_name}")
                response_text = f"Error: Unsupported LLM provider '{self.provider_name}'"
                
        except Exception as e:
            logger.error(f"Error executing prompt: {str(e)}")
            response_text = f"Error executing prompt: {str(e)}"
            
        execution_time = time.time() - start_time
        
        return {
            "text": response_text,
            "model": self.model_name,
            "tokens": token_count,
            "execution_time": execution_time
        }


# Global singleton instance for the application to use
_executor = None

def get_llm_executor() -> LLMExecutor:
    """
    Get or create the LLM executor singleton.
    
    Returns:
        LLMExecutor instance
    """
    global _executor
    if _executor is None:
        _executor = LLMExecutor()
    return _executor
