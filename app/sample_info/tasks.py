from dataclasses import dataclass
from typing import List

@dataclass
class TaskDescription:
    title: str
    description: str
    objectives: List[str]
    items: List[str] = None

def desert_survival_task() -> TaskDescription:
    """Create a desert survival scenario task."""
    return TaskDescription(
        title="Desert Survival Scenario",
        description="""Your group has crash-landed in the Sonoran Desert. The nearest civilization is approximately 70 miles away. 
        Your task is to rank the following items in order of importance for your survival.""",
        objectives=[
            "Discuss and evaluate each item's potential uses",
            "Rank items based on their survival value",
            "Reach group consensus on final rankings"
        ],
        items=[
            "A magnetic compass",
            "A large plastic water container (1 gallon)",
            "A sectional air map",
            "A flashlight",
            "A book about edible desert animals",
            "A jacket for each person",
            "A cosmetic mirror",
            "A bottle of 100 salt tablets",
            "1 quart of water per person",
            "A parachute (red and white)",
            "A pair of sunglasses per person",
            "A first aid kit",
            "A knife"
        ]
    )