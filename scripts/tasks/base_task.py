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
    def get_evaluator_prompt(self, ask: str, constraints: list[str], generated_outputs: dict[str, str], context: dict[str, str]) -> str:
        """Return the prompt for the evaluator phase.
        
        Args:
            ask: The user's request.
            constraints: Hard constraints the plan must respect.
            generated_outputs: Dictionary mapping filename to its generated text content.
            context: Dictionary mapping filename to its text content.
        """
        pass

    @abc.abstractmethod
    def get_refiner_prompt(self, ask: str, constraints: list[str], generated_outputs: dict[str, str], evaluation: dict[str, Any], context: dict[str, str], history: list[dict[str, Any]]) -> str:
        """Return the prompt for the refiner phase.
        
        Args:
            ask: The user's request.
            constraints: Hard constraints the plan must respect.
            generated_outputs: Dictionary mapping filename to its generated text content.
            evaluation: The parsed JSON output from the evaluator.
            context: Dictionary mapping filename to its text content.
            history: Compact summaries of prior iterations (scores + findings) so
                the refiner does not reintroduce findings already resolved.
        """
        pass

    @abc.abstractmethod
    def is_strong_pass(self, evaluation: dict[str, Any]) -> bool:
        """Determine if the evaluation implies a strong-confidence pass.

        Implementations must derive this from scores/findings/confidence, NOT
        from the model's self-reported ``pass`` field, which is unreliable.
        """
        pass

    @abc.abstractmethod
    def is_soft_pass(self, evaluation: dict[str, Any]) -> bool:
        """A weaker acceptance used when the loop stalls (no-progress).

        True when the plan is good enough to ship even though it did not meet
        the strong-pass bar — e.g. no critical findings and confidence above
        a relaxed threshold. Used so the loop does not regress a fine plan.
        """
        pass

    @abc.abstractmethod
    def required_evaluation_fields(self) -> list[str]:
        """Fields a valid evaluation object must contain for the loop to act on it."""
        pass
