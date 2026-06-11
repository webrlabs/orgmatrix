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
        stream: bool = False,
        max_attempts: int = 2,
        request_timeout: float = 60.0
    ) -> Dict[str, Any]:
        """
        Execute a prompt with the LLM provider and return the response.

        Args:
            prompt: The prompt to send to the LLM
            system_prompt: Optional system prompt to guide the model's behavior
            max_tokens: Maximum number of tokens to generate
            temperature: Temperature parameter for controlling randomness
            stream: Whether to stream the response (not used in current implementation)
            max_attempts: Maximum number of attempts (including the first) before giving up
            request_timeout: Per-request timeout in seconds, passed to clients that support it

        Returns:
            Dictionary with keys:
                - error (bool): True if the call failed, False on success
                - text (str): The completion text on success, "" on failure
                - error_message (str): Reason for failure ("" on success)
                - model (str): The model name
                - tokens (int): Token count (0 on failure)
                - execution_time (float): Wall-clock time spent
        """
        start_time = time.time()
        last_error = None
        # Ensure at least one attempt regardless of caller input.
        attempts = max(1, int(max_attempts))

        for attempt in range(1, attempts + 1):
            try:
                response_text, token_count = self._dispatch_provider_call(
                    prompt=prompt,
                    system_prompt=system_prompt,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    request_timeout=request_timeout,
                )

                execution_time = time.time() - start_time
                return {
                    "error": False,
                    "text": response_text,
                    "error_message": "",
                    "model": self.model_name,
                    "tokens": token_count,
                    "execution_time": execution_time,
                }

            except Exception as e:
                last_error = str(e)
                logger.error(
                    f"Error executing prompt (attempt {attempt}/{attempts}): {last_error}"
                )
                # Back off briefly before retrying, but not after the final attempt.
                if attempt < attempts:
                    time.sleep(min(2 ** (attempt - 1), 5))

        # All attempts exhausted -> failure result.
        execution_time = time.time() - start_time
        logger.error(
            f"Prompt execution failed after {attempts} attempt(s): {last_error}"
        )
        return {
            "error": True,
            "text": "",
            "error_message": last_error or "Unknown error executing prompt",
            "model": self.model_name,
            "tokens": 0,
            "execution_time": execution_time,
        }

    def _dispatch_provider_call(
        self,
        prompt: str,
        system_prompt: Optional[str],
        max_tokens: int,
        temperature: float,
        request_timeout: float,
    ) -> "tuple[str, int]":
        """
        Perform a single provider call and return (response_text, token_count).

        Raises an exception on any failure so the caller can apply retry/error
        handling. Unsupported providers raise ValueError.
        """
        if self.provider_name == "openai":
            import openai

            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            # Newer OpenAI models require `max_completion_tokens` (not the
            # deprecated `max_tokens`); some reasoning models also reject a
            # non-default temperature. Build params accordingly and retry once
            # without temperature if the model refuses it.
            params = {
                "model": self.model_name,
                "messages": messages,
                "max_completion_tokens": max_tokens,
                "temperature": temperature,
                "timeout": request_timeout,
            }
            try:
                response = self.client.chat.completions.create(**params)
            except openai.BadRequestError as e:
                if "temperature" in str(e).lower():
                    params.pop("temperature", None)
                    response = self.client.chat.completions.create(**params)
                else:
                    raise

            response_text = response.choices[0].message.content
            token_count = self._extract_total_tokens(getattr(response, "usage", None))
            return response_text, token_count

        elif self.provider_name == "anthropic":
            message = self.client.messages.create(
                model=self.model_name,
                max_tokens=max_tokens,
                temperature=temperature,
                system=system_prompt if system_prompt else None,
                messages=[{"role": "user", "content": prompt}],
                timeout=request_timeout,
            )

            response_text = message.content[0].text
            usage = getattr(message, "usage", None)
            input_tokens = getattr(usage, "input_tokens", 0) or 0
            output_tokens = getattr(usage, "output_tokens", 0) or 0
            token_count = input_tokens + output_tokens
            return response_text, token_count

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
            return response_text, token_count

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
            return response_text, token_count

        elif self.provider_name == "vllm":
            messages = []
            if system_prompt:
                messages.append({"role": "system", "content": system_prompt})
            messages.append({"role": "user", "content": prompt})

            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                timeout=request_timeout,
            )

            response_text = response.choices[0].message.content
            # The usage object is an OpenAI pydantic model, not a dict, so we
            # cannot call .get() on it. Use getattr to safely read the count.
            token_count = self._extract_total_tokens(getattr(response, "usage", None))
            return response_text, token_count

        else:
            logger.error(f"Unsupported provider: {self.provider_name}")
            raise ValueError(f"Unsupported LLM provider '{self.provider_name}'")

    @staticmethod
    def _extract_total_tokens(usage: Any) -> int:
        """
        Safely extract total token count from an OpenAI-style usage object.

        The usage object may be a pydantic model (attribute access), a dict, or
        None. Returns 0 if no count is available.
        """
        if usage is None:
            return 0
        if isinstance(usage, dict):
            return usage.get("total_tokens", 0) or 0
        return getattr(usage, "total_tokens", 0) or 0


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
