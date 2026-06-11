"""
Diagnostic: verify LLM connectivity with one live call.

    python manage.py test_llm

Reports the configured provider/model, whether the API key is present, and the
result of a tiny completion through the hardened executor. Useful locally and on
the server (e.g. `heroku run python manage.py test_llm`) to confirm the AI stack
actually works before relying on resume parsing / AI workflows.
"""

import os

from django.core.management.base import BaseCommand

from app.llm.provider import get_llm_provider
from app.llm.executor import get_llm_executor

KEY_ENV = {
    'openai': 'OPENAI_API_KEY',
    'anthropic': 'ANTHROPIC_API_KEY',
    'google': 'GOOGLE_API_KEY',
}


class Command(BaseCommand):
    help = "Verify LLM connectivity by making one tiny live completion call."

    def add_arguments(self, parser):
        parser.add_argument('--prompt', default='Reply with exactly: OK',
                            help='Prompt to send (default: a trivial OK check).')

    def handle(self, *args, **options):
        provider, model = get_llm_provider()
        self.stdout.write(f"Provider : {provider}")
        self.stdout.write(f"Model    : {model}")

        key_env = KEY_ENV.get(provider)
        if key_env:
            present = bool(os.getenv(key_env))
            self.stdout.write(f"{key_env} : {'present' if present else 'MISSING'}")
            if not present:
                self.stderr.write(self.style.ERROR(
                    f"{key_env} is not set — the call will fail. Set it in .env (local) "
                    f"or as a config var (Heroku)."
                ))

        self.stdout.write("Calling the model...")
        result = get_llm_executor().execute_prompt(
            prompt=options['prompt'], max_tokens=10, temperature=0
        )

        if result.get('error'):
            self.stderr.write(self.style.ERROR(
                f"FAILED: {result.get('error_message')}\n"
                f"(If this is a connection/SSL error, check network egress and the "
                f"certificate store; if it's auth, check the API key.)"
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"SUCCESS -> {result.get('text')!r}  "
                f"[model={result.get('model')}, tokens={result.get('tokens')}, "
                f"{result.get('execution_time', 0):.1f}s]"
            ))
            self.stdout.write(self.style.SUCCESS("LLM connectivity is working."))
