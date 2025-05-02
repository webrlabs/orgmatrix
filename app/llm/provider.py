import os
import logging

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Default LLM provider and model names
DEFAULT_LLM_PROVIDER = "openai"
DEFAULT_MODEL_NAME = "gpt-4o"

def get_llm_provider():
    """
    Returns the LLM provider and model name based on environment variables.
    If no provider is specified, defaults to OpenAI.
    """
    # Get provider and model from environment variables
    provider = os.getenv("DEFAULT_LLM_PROVIDER", DEFAULT_LLM_PROVIDER)
    model_name = os.getenv("DEFAULT_MODEL_NAME", DEFAULT_MODEL_NAME)
    
    # Configure the model based on the provider
    if provider == "openai":
        model = f"gpt-4o"
        if not os.getenv("OPENAI_API_KEY"):
            logger.warning("OPENAI_API_KEY not found in environment variables")
    elif provider == "anthropic":
        model = "claude-3-opus-20240229"
        if not os.getenv("ANTHROPIC_API_KEY"):
            logger.warning("ANTHROPIC_API_KEY not found in environment variables")
    elif provider == "google":
        model = "gemini-1.5-pro"
        if not os.getenv("GOOGLE_API_KEY"):
            logger.warning("GOOGLE_API_KEY not found in environment variables")
    elif provider == "ollama":
        model = "llama3:70b"
        base_url = os.getenv("OLLAMA_API_BASE", "http://localhost:11434")
        os.environ["OLLAMA_API_BASE"] = base_url
    elif provider == "vllm":
        # VLLM requires a different setup
        model = os.getenv("VLLM_MODEL", "meta-llama/Llama-2-70b-chat-hf")
        base_url = os.getenv("VLLM_API_BASE", "http://localhost:8000/v1")
        os.environ["VLLM_API_BASE"] = base_url
    else:
        # Default to OpenAI if provider is not recognized
        logger.warning(f"Unrecognized provider: {provider}, defaulting to OpenAI")
        provider = "openai"
        model = "gpt-4o"
    
    # Override the model name if specified in environment
    if model_name:
        model = model_name
        
    logger.info(f"Using LLM provider: {provider}, model: {model}")

    return provider, model