from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple
import numpy as np

@dataclass
class BFIQuestion:
    """Represents a single BFI question"""
    question_id: str  # e.g., "BFI1", "BFI2"
    question_text: str
    trait: str  # "EXT", "AGR", "CON", "NEU", "OPEN"
    direction: str  # "forward" or "reverse"
    scale_range: Tuple[int, int] = (1, 5)

@dataclass
class BFISurvey:
    """Represents the complete BFI survey"""
    questions: List[BFIQuestion] = field(default_factory=list)
    
    def add_question(self, question: BFIQuestion):
        """Add a question to the survey"""
        self.questions.append(question)
    
    def get_questions_by_trait(self, trait: str) -> List[BFIQuestion]:
        """Get all questions for a specific trait"""
        return [q for q in self.questions if q.trait == trait]
    
    def get_forward_questions(self, trait: str) -> List[str]:
        """Get question IDs for forward-scored questions of a trait"""
        return [q.question_id for q in self.get_questions_by_trait(trait) if q.direction == "forward"]
    
    def get_reverse_questions(self, trait: str) -> List[str]:
        """Get question IDs for reverse-scored questions of a trait"""
        return [q.question_id for q in self.get_questions_by_trait(trait) if q.direction == "reverse"]

@dataclass
class BFIScores:
    """Represents BFI personality scores"""
    extraversion: float = 0.0
    agreeableness: float = 0.0
    conscientiousness: float = 0.0
    neuroticism: float = 0.0
    openness: float = 0.0
    
    def to_dict(self) -> Dict[str, float]:
        """Convert scores to dictionary"""
        return {
            "extraversion": self.extraversion,
            "agreeableness": self.agreeableness,
            "conscientiousness": self.conscientiousness,
            "neuroticism": self.neuroticism,
            "openness": self.openness
        }

class BFIScorer:
    """Handles scoring of BFI responses"""
    
    def __init__(self, survey: BFISurvey):
        self.survey = survey
    
    def score_responses(self, responses: Dict[str, int]) -> BFIScores:
        """Score BFI responses according to the R syntax provided"""
        scores = BFIScores()
        
        # Score each trait according to the R syntax
        scores.extraversion = self._score_trait("EXT", responses)
        scores.agreeableness = self._score_trait("AGR", responses)
        scores.conscientiousness = self._score_trait("CON", responses)
        scores.neuroticism = self._score_trait("NEU", responses)
        scores.openness = self._score_trait("OPEN", responses)
        
        return scores
    
    def _score_trait(self, trait: str, responses: Dict[str, int]) -> float:
        """Score a specific trait"""
        forward_questions = self.survey.get_forward_questions(trait)
        reverse_questions = self.survey.get_reverse_questions(trait)
        
        # Score forward questions (1-5 scale)
        forward_score = sum(responses.get(q, 0) for q in forward_questions)
        
        # Score reverse questions (reverse 1-5 scale: 1->5, 2->4, 3->3, 4->2, 5->1)
        reverse_score = sum(6 - responses.get(q, 0) for q in reverse_questions)
        
        # Calculate total score
        total_score = forward_score + reverse_score
        
        # Calculate average score
        total_questions = len(forward_questions) + len(reverse_questions)
        if total_questions == 0:
            return 0.0
        
        return total_score / total_questions

def create_standard_bfi_survey() -> BFISurvey:
    """Create the standard 44-item BFI survey"""
    survey = BFISurvey()
    
    # Define questions based on the actual BFI.txt file
    questions_data = [
        # Extraversion (EXT) - Based on R syntax: Forward= c('BFI1', 'BFI11', 'BFI26', 'BFI36'), Reverse= c('BFI6', 'BFI21', 'BFI31')
        ("BFI1", "Talks a lot", "EXT", "forward"),
        ("BFI6", "Keeps their thoughts to themselves", "EXT", "reverse"),
        ("BFI11", "Has a lot of energy", "EXT", "forward"),
        ("BFI21", "Tends to be quiet", "EXT", "reverse"),
        ("BFI26", "Has a good, strong personality", "EXT", "forward"),
        ("BFI31", "Is kind of shy", "EXT", "reverse"),
        ("BFI36", "Is outgoing; likes to be with people", "EXT", "forward"),
        
        # Agreeableness (AGR) - Based on R syntax: Forward= c('BFI7', 'BFI17', 'BFI22', 'BFI32', 'BFI42'), Reverse= c('BFI2', 'BFI12', 'BFI27', 'BFI37')
        ("BFI2", "Notices other people's weak points", "AGR", "reverse"),
        ("BFI7", "Is helpful and not selfish with others", "AGR", "forward"),
        ("BFI12", "Starts arguments with others", "AGR", "reverse"),
        ("BFI17", "Forgives others easily", "AGR", "forward"),
        ("BFI22", "Usually trusts people", "AGR", "forward"),
        ("BFI27", "Can be cold and distant with others", "AGR", "reverse"),
        ("BFI32", "Kind and considerate to almost everyone", "AGR", "forward"),
        ("BFI37", "Is sometimes rude to others", "AGR", "reverse"),
        ("BFI42", "Likes to cooperate; goes along with others", "AGR", "forward"),
        
        # Conscientiousness (CON) - Based on R syntax: Forward= c('BFI3', 'BFI13', 'BFI28', 'BFI33', 'BFI38'), Reverse= c('BFI8', 'BFI18', 'BFI23', 'BFI43')
        ("BFI3", "Does things carefully and completely", "CON", "forward"),
        ("BFI8", "Can be kind of careless", "CON", "reverse"),
        ("BFI13", "Is a good, hard worker", "CON", "forward"),
        ("BFI18", "Isn't very organized", "CON", "reverse"),
        ("BFI23", "Tends to be lazy", "CON", "reverse"),
        ("BFI28", "Keeps working until things are done", "CON", "forward"),
        ("BFI33", "Does things quickly and carefully", "CON", "forward"),
        ("BFI38", "Makes plans and sticks to them", "CON", "forward"),
        ("BFI43", "Has trouble paying attention", "CON", "reverse"),
        
        # Neuroticism (NEU) - Based on R syntax: Forward= c('BFI4', 'BFI14', 'BFI19', 'BFI29', 'BFI39'), Reverse= c('BFI9', 'BFI24', 'BFI34')
        ("BFI4", "Is sad, depressed", "NEU", "forward"),
        ("BFI9", "Is relaxed, handles stress well", "NEU", "reverse"),
        ("BFI14", "Can be tense; not always easy going", "NEU", "forward"),
        ("BFI19", "Worries a lot", "NEU", "forward"),
        ("BFI24", "Doesn't get upset easily; steady", "NEU", "reverse"),
        ("BFI29", "Can be moody", "NEU", "forward"),
        ("BFI34", "Stays calm in difficult situations", "NEU", "reverse"),
        ("BFI39", "Get nervous easily", "NEU", "forward"),
        
        # Openness (OPEN) - Based on R syntax: Forward= c('BFI5', 'BFI10', 'BFI15', 'BFI20', 'BFI25', 'BFI30', 'BFI40', 'BFI44'), Reverse= c('BFI35', 'BFI41')
        ("BFI5", "Is original, comes up with new ideas", "OPEN", "forward"),
        ("BFI10", "Is curious about lots of different things", "OPEN", "forward"),
        ("BFI15", "Clever; thinks a lot", "OPEN", "forward"),
        ("BFI16", "Makes things exciting", "OPEN", "forward"),  # Note: BFI16 not in R syntax but in BFI.txt
        ("BFI20", "Has a good, active imagination", "OPEN", "forward"),
        ("BFI25", "Is creative and inventive", "OPEN", "forward"),
        ("BFI30", "Likes artistic and creative experiences", "OPEN", "forward"),
        ("BFI35", "Likes work that is the same every time", "OPEN", "reverse"),
        ("BFI40", "Likes to think and play with ideas", "OPEN", "forward"),
        ("BFI41", "Doesn't like artistic things (plays, music)", "OPEN", "reverse"),
        ("BFI44", "Knows a lot about art, music and books", "OPEN", "forward"),
    ]
    
    for question_id, question_text, trait, direction in questions_data:
        question = BFIQuestion(
            question_id=question_id,
            question_text=question_text,
            trait=trait,
            direction=direction
        )
        survey.add_question(question)
    
    return survey
