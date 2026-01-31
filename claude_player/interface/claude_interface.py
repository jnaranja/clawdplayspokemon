import os
import logging
import json
import time
from collections import deque
from typing import List, Dict, Any
from dotenv import load_dotenv
import anthropic
from claude_player.config.config_class import ConfigClass
from claude_player.utils.game_utils import button_rules
from claude_player.config.config_loader import Config


class RateLimiter:
    """Rate limiter for Claude API calls with sliding window."""

    def __init__(self, rpm_limit: int = 50, input_tpm_limit: int = 30000, output_tpm_limit: int = 10000, on_wait_callback=None):
        """Initialize rate limiter with limits.

        Args:
            rpm_limit: Maximum requests per minute
            input_tpm_limit: Maximum input tokens per minute
            output_tpm_limit: Maximum output tokens per minute
            on_wait_callback: Optional callback(message) called when rate limit waiting starts
        """
        self.rpm_limit = rpm_limit
        self.input_tpm_limit = input_tpm_limit
        self.output_tpm_limit = output_tpm_limit
        self.on_wait_callback = on_wait_callback

        # Track request timestamps and token counts (timestamp, input_tokens, output_tokens)
        self.requests = deque()

    def _clean_old_requests(self):
        """Remove requests older than 60 seconds."""
        current_time = time.time()
        while self.requests and (current_time - self.requests[0][0]) > 60:
            self.requests.popleft()

    def _get_current_usage(self):
        """Get current usage within the sliding window."""
        self._clean_old_requests()
        request_count = len(self.requests)
        input_tokens = sum(r[1] for r in self.requests)
        output_tokens = sum(r[2] for r in self.requests)
        return request_count, input_tokens, output_tokens

    def wait_if_needed(self, estimated_input_tokens: int = 0):
        """Wait if we're approaching rate limits.

        Args:
            estimated_input_tokens: Estimated input tokens for the next request
        """
        while True:
            self._clean_old_requests()
            request_count, input_tokens, output_tokens = self._get_current_usage()

            # Check if we need to wait
            needs_wait = False
            wait_reason = ""

            # Check RPM limit (leave buffer of 5)
            if request_count >= self.rpm_limit - 5:
                needs_wait = True
                wait_reason = f"RPM limit ({request_count}/{self.rpm_limit})"

            # Check input token limit (leave 10% buffer)
            elif (input_tokens + estimated_input_tokens) >= self.input_tpm_limit * 0.9:
                needs_wait = True
                wait_reason = f"Input TPM limit ({input_tokens}/{self.input_tpm_limit})"

            if needs_wait:
                # Calculate how long until oldest request expires
                if self.requests:
                    oldest_time = self.requests[0][0]
                    wait_time = max(1, 61 - (time.time() - oldest_time))
                else:
                    wait_time = 1

                wait_msg = f"Rate limit approaching: {wait_reason}. Waiting {wait_time:.1f}s"
                logging.warning(wait_msg)
                if self.on_wait_callback:
                    self.on_wait_callback(wait_msg)
                time.sleep(min(wait_time, 10))  # Wait in chunks of max 10 seconds
            else:
                break

    def record_request(self, input_tokens: int, output_tokens: int):
        """Record a completed request for rate limiting tracking.

        Args:
            input_tokens: Number of input tokens used
            output_tokens: Number of output tokens used
        """
        self.requests.append((time.time(), input_tokens, output_tokens))

        # Log current usage
        request_count, total_input, total_output = self._get_current_usage()
        logging.info(f"Rate limit status: {request_count}/{self.rpm_limit} RPM, "
                    f"{total_input}/{self.input_tpm_limit} input TPM, "
                    f"{total_output}/{self.output_tpm_limit} output TPM")


class ClaudeInterface:
    """Interface for interacting with the Claude API."""

    def __init__(self, config: ConfigClass = None, on_rate_limit_wait=None):
        """Initialize the Claude interface.

        Args:
            config: Configuration object
            on_rate_limit_wait: Optional callback(message) called when rate limit waiting starts
        """
        load_dotenv()
        self.client = anthropic.Client(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.config = config  # Store the config object
        self.on_rate_limit_wait = on_rate_limit_wait

        # Initialize rate limiter with Haiku limits (configurable)
        rate_limits = getattr(config, 'RATE_LIMITS', {}) if config else {}
        self.rate_limiter = RateLimiter(
            rpm_limit=rate_limits.get('RPM', 50),
            input_tpm_limit=rate_limits.get('INPUT_TPM', 50000),
            output_tpm_limit=rate_limits.get('OUTPUT_TPM', 10000),
            on_wait_callback=on_rate_limit_wait
        )
    
    def generate_system_prompt(self) -> str:
        """Generate the system prompt for Claude."""
        
        mode_specific_info = ""
        if self.config and self.config.EMULATION_MODE == "continuous":
            mode_specific_info = f"""
You are operating in continuous mode where the game is running in real-time at 1x speed.
Your analysis is performed approximately every {self.config.CONTINUOUS_ANALYSIS_INTERVAL} seconds, but this may be slower if you take longer to analyze the game state.

CRITICAL TIMING RULES FOR CONTINUOUS MODE:
1. The game continues running while you think - screenshots may be STALE by the time you respond
2. There is a delay between when you see a screenshot and when your inputs actually execute
3. KEEP INPUTS SHORT: Use only 1-3 button presses per send_inputs call
   - BAD: "R5 D1 A1 R10 D1 A1" (too long, game state will change)
   - GOOD: "R2 A1" (short, verifiable)
4. For complex navigation (menus, text entry), send ONE action at a time and wait for feedback
5. You will receive [ACTION FEEDBACK] showing the result of your previous inputs - USE THIS to verify before continuing
6. If the action feedback shows unexpected results, STOP and reassess the current state

When you see [ACTION FEEDBACK], compare it to what you expected:
- If it matches: continue with your plan
- If it differs: adapt your next action to the actual current state

Make decisions based on the screenshot but expect the game to have progressed.
"""
        
        # Add information about dynamic thinking if available
        thinking_info = ""
        if self.config.ACTION.get("DYNAMIC_THINKING", False):
            thinking_info = """
<thinking_control>
You have access to a tool called 'toggle_thinking' that allows you to control your thinking capability.

When thinking is ON:
- You can think more deeply about complex problems
- Your reasoning is generally better and more thorough
- API calls take longer and use more tokens

When thinking is OFF:
- Responses are faster and use fewer tokens
- Better for simple tasks (menu navigation, basic movements)
- IMPORTANT: Your thinking capabilities will be completely disabled, which may reduce your ability to reason about complex situations
- CAUTION: Without thinking, you may not recognize when complex reasoning is needed again

RECOMMENDATION: Only turn thinking OFF for very simple, straightforward tasks when you're confident you won't need complex reasoning. Always turn thinking back ON when approaching any decision point or complex situation.

You can toggle thinking on or off at any time using the toggle_thinking tool.
</thinking_control>
"""
        
        # Add custom instructions from config if available
        custom_instructions = ""
        if self.config and hasattr(self.config, 'CUSTOM_INSTRUCTIONS') and self.config.CUSTOM_INSTRUCTIONS:
            custom_instructions = f"\n{self.config.CUSTOM_INSTRUCTIONS}\n"
        
        return f"""You are an AI agent designed to play video games. You will be given frames from a video game and must use the provided tools to interact with the game. You are also given tools to give yourself a long term memory, as you can only keep a few messages in your short term memory. Your ultimate objective is to defeat the game.

<notation>
{button_rules}
</notation>

{mode_specific_info}

{thinking_info}

<custom_instructions>
{custom_instructions}
</custom_instructions>

Always use the tools provided to you to interact with the game.
"""
    
    def send_request(
            self,
            mode_config: Dict[str, Any],
            system_prompt: str,
            chat_history: List[Dict[str, Any]],
            tools: List[Dict[str, Any]]
        ) -> Any:
        """Send a request to the Claude API using mode configuration."""
        try:
            # Initialize an empty list for collecting beta features
            betas = []

            # Add token-efficient-tools beta if enabled
            if mode_config.get("EFFICIENT_TOOLS", False):
                betas.append("token-efficient-tools-2025-02-19")

            thinking_enabled = mode_config.get("THINKING", False)

            # Wait if approaching rate limits before making the request
            # Estimate input tokens (rough: 4 chars per token for text, ~1500 for images)
            estimated_input = len(system_prompt) // 4 + len(str(chat_history)) // 4
            self.rate_limiter.wait_if_needed(estimated_input)

            # Create API request params (without betas by default)
            request_params = {
                "model": mode_config["MODEL"],
                "max_tokens": mode_config["MAX_TOKENS"],
                "tools": tools,
                "system": system_prompt,
                "messages": chat_history,
            }

            if thinking_enabled:
                request_params["thinking"] = {
                    "type": "enabled",
                    "budget_tokens": mode_config["THINKING_BUDGET"]
                }

            # Only add betas parameter if we have at least one beta feature enabled
            if betas:
                request_params["betas"] = betas

            response = self.client.beta.messages.create(**request_params)

            # Record actual token usage from response
            input_tokens = getattr(response.usage, 'input_tokens', 0)
            output_tokens = getattr(response.usage, 'output_tokens', 0)
            self.rate_limiter.record_request(input_tokens, output_tokens)

            logging.info(f"Request used {input_tokens} input tokens, {output_tokens} output tokens")

            return response
        except anthropic.RateLimitError as e:
            logging.warning(f"Rate limit hit, waiting 60 seconds: {str(e)}")
            time.sleep(60)
            # Retry once after waiting
            return self.send_request(mode_config, system_prompt, chat_history, tools)
        except Exception as e:
            logging.error(f"ERROR in Claude API request: {str(e)}")
            raise 