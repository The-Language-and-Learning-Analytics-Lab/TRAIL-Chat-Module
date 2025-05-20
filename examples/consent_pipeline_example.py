import os
import sys
import pandas as pd
from datetime import datetime

# Add the project root directory to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, project_root)

from app.utils.consent_pipeline import ConsentProcessor

def process_consent_form(form_url: str, team_size: int = 3) -> pd.DataFrame:
    """
    Process consent form and create team assignments.
    
    Args:
        form_url (str): URL of the consent form
        team_size (int): Target size for each team
        
    Returns:
        pd.DataFrame: DataFrame containing team assignments
    """
    processor = ConsentProcessor()
    assignments = processor.process_consent_form(form_url, team_size)
    return assignments

if __name__ == "__main__":
    # Example usage
    form_url = "https://docs.google.com/forms/d/1x3J3QdS5r2BnDu1hYuy1fg0wZC83KPRmuFQkz5JtESc/edit#responses"
    team_size = 3
    
    try:
        assignments = process_consent_form(form_url, team_size)
        print(f"\nProcessed {len(assignments)} participants")
    except Exception as e:
        print(f"Error: {str(e)}") 