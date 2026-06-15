from __future__ import annotations

import abc
from typing import Any


class AdversarialTask(abc.ABC):
    """Interface for an adversarial generator-evaluator-refiner task."""

    @abc.abstractmethod
    def expected_generator_outputs(self) -> list[str]:
        """Return the list of filenames the generator and refiner must produce."""
        pass

    @abc.abstractmethod
    def expected_evaluator_outputs(self) -> list[str]:
        """Return the list of filenames the evaluator must produce."""
        pass

    @abc.abstractmethod
    def get_generator_prompt(self, ask: str, constraints: list[str], context: dict[str, str]) -> str:
        """Return the prompt for the generator phase.
        
        Args:
            ask: The user's request.
            constraints: List of hard constraints.
            context: Dictionary mapping filename to its text content.
        """
        pass

    @abc.abstractmethod
    def get_evaluator_prompt(self, ask: str, generated_outputs: dict[str, str]) -> str:
        """Return the prompt for the evaluator phase.
        
        Args:
            ask: The user's request.
            generated_outputs: Dictionary mapping filename to its generated text content.
        """
        pass

    @abc.abstractmethod
    def get_refiner_prompt(self, ask: str, generated_outputs: dict[str, str], evaluation: dict[str, Any]) -> str:
        """Return the prompt for the refiner phase.
        
        Args:
            ask: The user's request.
            generated_outputs: Dictionary mapping filename to its generated text content.
            evaluation: The parsed JSON output from the evaluator.
        """
        pass

    @abc.abstractmethod
    def is_strong_pass(self, evaluation: dict[str, Any]) -> bool:
        """Determine if the evaluation implies a strong-confidence pass."""
        pass
