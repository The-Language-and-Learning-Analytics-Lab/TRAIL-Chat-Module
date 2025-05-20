import random
import pandas as pd
from typing import Union, List

def randomized_team_assignment(participants: Union[pd.DataFrame, List[str]], team_size: int, conditions: List[str] = ['control', 'treatment']) -> tuple[dict[str, str], dict[str, str]]:
    """
    Randomly assigns participants to teams and conditions, ensuring treatment teams have one less member.
    Will adjust team sizes as needed to accommodate all participants.
    
    Args:
        participants: Either a DataFrame with 'respondent_email' column or a list of participant identifiers
        team_size: Target size for control teams (treatment teams will be team_size - 1)
        conditions: List of conditions to assign (default: ['control', 'treatment'])
        
    Returns:
        tuple[dict[str, str], dict[str, str]]: Tuple of (team_assignments, condition_assignments)
    """
    # Handle different input types
    if isinstance(participants, pd.DataFrame):
        participant_ids = participants['respondent_email'].tolist()
    else:
        participant_ids = list(participants)  # Make a copy of the list
    
    # Shuffle participant IDs
    random.shuffle(participant_ids)
    
    # Calculate number of teams needed
    num_participants = len(participant_ids)
    
    # Initialize assignments
    team_assignments = {}
    team_conditions = {}
    team_sizes = {}
    
    # First, determine how many teams we need
    # We'll try to have roughly equal numbers of control and treatment teams
    # Each control team has team_size members, each treatment team has team_size-1 members
    avg_team_size = (team_size + (team_size - 1)) / 2
    num_teams = max(2, round(num_participants / avg_team_size))
    
    # Ensure even number of teams
    if num_teams % 2 != 0:
        num_teams += 1
    
    # Assign conditions to teams
    team_conditions = {}
    for i in range(num_teams):
        team_id = str(i + 1)  # Just use the number as team_id
        # Alternate between control and treatment
        condition = conditions[i % len(conditions)]
        team_conditions[team_id] = condition
        team_sizes[team_id] = 0
    
    # Shuffle the team IDs to randomize assignment
    team_ids = list(team_conditions.keys())
    random.shuffle(team_ids)
    
    # First pass: Try to assign participants to teams with target sizes
    remaining_participants = []
    for participant_id in participant_ids:
        assigned = False
        for team_id in team_ids:
            condition = team_conditions[team_id]
            target_size = team_size - 1 if condition == 'treatment' else team_size
            
            if team_sizes[team_id] < target_size:
                team_assignments[participant_id] = team_id
                team_sizes[team_id] += 1
                assigned = True
                break
        
        if not assigned:
            remaining_participants.append(participant_id)
    
    # Second pass: Assign remaining participants to teams with smallest sizes
    for participant_id in remaining_participants:
        # Find team with smallest size
        smallest_team = min(team_ids, key=lambda x: team_sizes[x])
        team_assignments[participant_id] = smallest_team
        team_sizes[smallest_team] += 1
    
    return team_assignments, team_conditions

def get_team_names(teams: dict[str, str]) -> list[str]:
    """
    Returns a list of unique team names from a team assignment dictionary.
    """
    return list(set(teams.values()))

def randomized_experiment_assignment(team_names: list[str], conditions = ['control', 'treatment']) -> dict[str, str]:
    """
    Randomly assigns teams to experimental conditions.
    Returns a dictionary mapping team names to condition IDs.
    """
    team_names_copy = team_names.copy()
    random.shuffle(team_names_copy)
    return {team: conditions[i % len(conditions)] for i, team in enumerate(team_names_copy)}
