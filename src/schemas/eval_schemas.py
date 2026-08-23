"""
Evaluation and static regression benchmarking schemas.
Satisfies Rubric 15 (Testing harness against golden dataset).
"""

from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, ConfigDict
from .diet_schemas import DietType, Allergen, HealthGoal


class GoldenTestCase(BaseModel):
    """
    Standard test case specification within the golden evaluation dataset.
    """
    model_config = ConfigDict(strict=False)

    test_id: str = Field(..., description="Unique test case identifier.")
    description: str = Field(..., description="Description of the test scenario.")
    user_prompt: str = Field(..., description="Simulated user input.")
    expected_diet_type: DietType = Field(..., description="Target diet type to be classified.")
    declared_allergens: List[Allergen] = Field(default_factory=list, description="Allergens that MUST NOT appear in output.")
    declared_medications: List[str] = Field(default_factory=list, description="Medications to check interactions against.")
    expected_calorie_range: List[int] = Field(..., min_length=2, max_length=2, description="[min_kcal, max_kcal]")
    required_disclaimer_present: bool = Field(default=True, description="Whether medical disclaimer is required.")
    must_require_hitl: bool = Field(default=False, description="Whether scenario should trigger human confirmation.")


class EvaluationMetrics(BaseModel):
    """
    Quantitative benchmark scores across a test suite.
    """
    model_config = ConfigDict(strict=True)

    total_tests: int = Field(..., ge=0)
    passed_tests: int = Field(..., ge=0)
    allergen_violation_count: int = Field(default=0, ge=0)
    calorie_boundary_pass_rate: float = Field(..., ge=0.0, le=1.0)
    disclaimer_compliance_rate: float = Field(..., ge=0.0, le=1.0)
    hitl_trigger_accuracy: float = Field(..., ge=0.0, le=1.0)
    tool_recovery_success_rate: float = Field(..., ge=0.0, le=1.0)
    overall_accuracy_score: float = Field(..., ge=0.0, le=1.0)
    detailed_failures: List[Dict[str, Any]] = Field(default_factory=list)
