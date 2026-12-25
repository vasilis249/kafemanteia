"""The one place that talks to the Claude API."""

import base64
from dataclasses import dataclass

import anthropic
from pydantic import BaseModel

FALLBACK_BETA = "server-side-fallback-2026-07-01"


class KafemanteiaError(Exception):
    """A problem worth showing to the user as it is."""


@dataclass
class Call:
    purpose: str
    served_by: str
    fallback: bool  # another model answered because the first one declined
    usd: float
    cache_read_tokens: int


class Claude:
    def __init__(self, config: dict, client: anthropic.Anthropic | None = None):
        self.config = config["api"]
        self._client = client
        self.calls: list[Call] = []

    @property
    def client(self):
        if self._client is None:
            self._client = anthropic.Anthropic()
        return self._client

    def ask[T: BaseModel](
        self, purpose: str, *, system: str, content: list[dict] | str, schema: type[T], effort: str | None = None
    ) -> T:
        """Ask for an answer in the given schema. One retry if the answer does not fit it."""
        for _ in range(2):
            try:
                message = self._send(system, content, schema, effort or self.config["effort"])
            except ValueError:  # cut-short or invalid JSON
                continue
            self._record(purpose, message)
            if message.stop_reason == "refusal":
                raise KafemanteiaError(f"The model declined this request ({purpose}).")
            if message.stop_reason == "max_tokens":
                raise KafemanteiaError(f"The answer was cut off ({purpose}). Raise api.max_tokens in config.toml.")
            if message.stop_reason == "end_turn" and message.parsed_output is not None:
                return message.parsed_output
        raise KafemanteiaError(f"The model did not return a usable answer ({purpose}). Please try again.")

    def _send(self, system, content, schema, effort):
        try:
            with self.client.beta.messages.stream(
                model=self.config["model"],
                max_tokens=self.config["max_tokens"],
                system=system,
                messages=[{"role": "user", "content": content}],
                output_format=schema,
                output_config={"effort": effort},
                betas=[FALLBACK_BETA],
                fallbacks="default",
            ) as stream:
                return stream.get_final_message()
        except anthropic.AuthenticationError as e:
            raise KafemanteiaError("The API key was refused. Check ANTHROPIC_API_KEY.") from e
        except anthropic.RateLimitError as e:
            raise KafemanteiaError("The API is rate limited right now. Try again in a minute.") from e
        except anthropic.APIStatusError as e:
            raise KafemanteiaError(f"The API returned an error ({e.status_code}): {e.message}") from e
        except anthropic.APIConnectionError as e:
            raise KafemanteiaError("Could not reach the Claude API. Check the internet connection.") from e
        except (anthropic.AnthropicError, TypeError) as e:
            if "auth" in str(e).lower() or "credential" in str(e).lower():
                raise KafemanteiaError("No API key found. Set ANTHROPIC_API_KEY first.") from e
            raise

    def _record(self, purpose, message):
        u, price = message.usage, self.config["usd_per_million_tokens"]
        read, write = u.cache_read_input_tokens or 0, u.cache_creation_input_tokens or 0
        usd = (
            u.input_tokens * price["input"] + write * price["cache_write"]
            + read * price["cache_read"] + u.output_tokens * price["output"]
        ) / 1e6
        fallback = any(step.type == "fallback_message" for step in u.iterations or [])
        self.calls.append(Call(purpose, message.model, fallback, usd, read))

    @property
    def usd(self) -> float:
        return sum(call.usd for call in self.calls)

    @property
    def fallback_used(self) -> bool:
        return any(call.fallback for call in self.calls)


def image_block(jpeg: bytes) -> dict:
    return {
        "type": "image",
        "source": {"type": "base64", "media_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()},
        "transformations": {"oversized_image": "error"},  # a silent resize would shift every pixel box
    }
