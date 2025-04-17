import random
import pandas as pd
from typing import Union, List

def randomized_team_assignment(participants: Union[pd.DataFrame, List[str]], team_size: int) -> dict[str, str]:
    """
    Randomly assigns participants to teams of specified size.
    
    Args:
        participants: Either a DataFrame with 'uci_id' column or a list of participant identifiers
        team_size: Target size for each team
        
    Returns:
        A dictionary mapping participant identifiers to their team IDs.
    """
    # Handle different input types
    if isinstance(participants, pd.DataFrame):
        participant_ids = participants['uci_id'].tolist()
    else:
        participant_ids = list(participants)  # Make a copy of the list
    
    # Shuffle participant IDs
    random.shuffle(participant_ids)
    
    # Create a team assignment dictionary
    teams = {}
    num_teams = (len(participant_ids) + team_size - 1) // team_size
    
    for i, participant_id in enumerate(participant_ids):
        team_id = f"Team {(i % num_teams) + 1}"
        teams[participant_id] = team_id
    
    return teams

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

# Example usage
# Option 1: Using a DataFrame
participants_df = pd.read_csv('app/sample_info/participants.csv')
print("Initial participants dataframe:")
print(participants_df)
print()

# Assign teams using DataFrame
team_size = 3
team_assignments = randomized_team_assignment(participants_df, team_size)
print("Team assignments dictionary (from DataFrame):")
print(team_assignments)
print()

# Add team assignments to the dataframe
participants_df['team_id'] = participants_df['uci_id'].map(team_assignments)
print("Participants with team assignments:")
print(participants_df)
print()

# Option 2: Using a list of participants
participant_list = ['alice', 'bob', 'charlie', 'dave', 'eve', 'frank', 'george', 'helen', 'ivy', 'jack']
team_assignments_from_list = randomized_team_assignment(participant_list, team_size=3)
print("Team assignments dictionary (from list):")
print(team_assignments_from_list)
print()

# Get team names and assign experimental conditions
team_names = get_team_names(team_assignments)
condition_assignments = randomized_experiment_assignment(team_names)
print("Condition assignments dictionary:")
print(condition_assignments)
print()

# Add condition assignments to the dataframe
participants_df['condition'] = participants_df['team_id'].map(condition_assignments)
print("Participants with experimental conditions:")
print(participants_df)
print()

# Get summary of team sizes and conditions
team_summary = participants_df.groupby(['team_id', 'condition']).size().reset_index(name='team_size')
print("Team summary (sizes and conditions):")
print(team_summary)
