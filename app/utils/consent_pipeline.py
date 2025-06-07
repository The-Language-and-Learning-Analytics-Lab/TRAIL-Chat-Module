import pandas as pd
from typing import Optional
import os
from datetime import datetime
from .forms_api import GoogleFormsAPI
from .rct_utils import randomized_team_assignment
from names_generator import generate_name

class ConsentProcessor:
    """Handles processing of consent form responses and team assignments."""
    
    def __init__(self, forms_api: Optional[GoogleFormsAPI] = None, ai_nickname: Optional[str] = None):
        """
        Initialize the consent processor.
        
        Args:
            forms_api (GoogleFormsAPI, optional): Instance of GoogleFormsAPI. If None, a new one will be created.
            ai_nickname (str, optional): Consistent nickname for the AI across all teams
        """
        self.forms_api = forms_api or GoogleFormsAPI()
        self._used_nicknames = set()
        self.ai_nickname = ai_nickname
        
        # Create team assignment data directory if it doesn't exist
        self.data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'team_assignment')
        os.makedirs(self.data_dir, exist_ok=True)
    
    def _generate_unique_nickname(self) -> str:
        """
        Generate a unique nickname that hasn't been used before.
        
        Returns:
            str: A unique nickname
        """
        while True:
            nickname = generate_name(style='capital')
            if nickname not in self._used_nicknames:
                self._used_nicknames.add(nickname)
                return nickname
    
    def _generate_unique_ai_nickname(self) -> str:
        """
        Generate a unique nickname for AI that hasn't been used before.
        
        Returns:
            str: A unique AI nickname
        """
        while True:
            nickname = generate_name(style='capital')
            if nickname not in self._used_nicknames:
                self._used_nicknames.add(nickname)
                return nickname
    
    def get_consented_participants(self, form_url: str) -> pd.DataFrame:
        """
        Get participants who have consented from a Google Form.
        
        Args:
            form_url (str): URL of the consent form
            
        Returns:
            pd.DataFrame: DataFrame containing consented participants
            
        Raises:
            ValueError: If no participants consented or if the consent question is not found
        """
        # Extract form ID and get responses
        form_id = self.forms_api.extract_form_id(form_url)
        responses = self.forms_api.get_form_responses(form_id)
        
        # Convert responses to DataFrame
        df = self.forms_api.responses_to_dataframe(responses)
        
        # Look for consent question by searching for keywords in column names
        consent_keywords = ['consent', 'agree', 'participate', 'voluntary']
        consent_col = None
        
        # Get the questions from the first response if available
        if responses and len(responses) > 0:
            first_response = responses[0]
            for q_num, question in enumerate(first_response.get('questions', [])):
                question_text = question.get('question', '').lower()
                if any(keyword in question_text for keyword in consent_keywords):
                    consent_col = f'q_{q_num}'
                    print(f"Found consent question: '{question.get('question')}' at column '{consent_col}'")
                    break
        
        # If no consent question found by keywords, check all question columns
        if not consent_col:
            question_cols = [col for col in df.columns if col.startswith('q_')]
            if not question_cols:
                raise ValueError("No question columns found in form responses")
            
            # Default to first question if no consent question found
            consent_col = question_cols[0]
            print(f"Warning: No explicit consent question found. Using first question column '{consent_col}'")
        
        # Filter for participants who consented (answered 'Yes')
        consented_participants = df[df[consent_col].str.lower() == 'yes']
        
        if len(consented_participants) == 0:
            raise ValueError("No participants found who consented")
            
        return consented_participants
    
    def create_team_assignments(self, participants: pd.DataFrame, team_size: int) -> pd.DataFrame:
        """
        Create team assignments for consented participants.
        Treatment teams will have one less member than control teams.
        
        Args:
            participants (pd.DataFrame): DataFrame containing consented participants
            team_size (int): Target size for control teams (treatment teams will be team_size - 1)
            
        Returns:
            pd.DataFrame: DataFrame containing team and condition assignments
        """
        # Use respondent_email as the identifier
        participant_emails = participants['respondent_email'].tolist()
        
        # Generate unique nicknames for each participant
        nicknames = [self._generate_unique_nickname() for _ in participant_emails]
        
        # Create team and condition assignments
        team_assignments, condition_assignments = randomized_team_assignment(participant_emails, team_size)
        
        # Create final DataFrame
        assignments_df = pd.DataFrame({
            'respondent_email': participant_emails,
            'nickname': nicknames,
            'team_id': [team_assignments[email] for email in participant_emails],
            'condition': [condition_assignments[team_assignments[email]] for email in participant_emails]
        })
        
        # Add AI to treatment teams with consistent nickname
        for team_id in assignments_df['team_id'].unique():
            if condition_assignments[team_id] == 'treatment':
                # Use the consistent AI nickname
                ai_nickname = self.ai_nickname or 'AI Teammate'
                # Check if AI is already added to this team
                team_data = assignments_df[assignments_df['team_id'] == team_id]
                if not any((team_data['respondent_email'] == 'assistant').values):
                    # Add a new row for the AI
                    ai_row = pd.DataFrame({
                        'respondent_email': ['assistant'],
                        'nickname': [ai_nickname],
                        'team_id': [team_id],
                        'condition': ['treatment']
                    })
                    assignments_df = pd.concat([assignments_df, ai_row], ignore_index=True)
        
        # Print team assignment summary
        print("\nTeam Assignment Summary:")
        print("=" * 50)
        print(f"Total participants: {len(participant_emails)}")
        print(f"Target team size: {team_size} (control), {team_size-1} (treatment)")
        print("\nTeam Details:")
        print("-" * 50)
        
        # Group by team and condition
        for team_id in sorted(assignments_df['team_id'].unique()):
            team_data = assignments_df[assignments_df['team_id'] == team_id]
            condition = team_data['condition'].iloc[0]
            size = len(team_data)
            print(f"\n{team_id} ({condition}): {size} members")
            print("-" * 30)
            for _, member in team_data.iterrows():
                print(f"  - {member['nickname']} ({member['respondent_email']})")
        
        # Print condition summary
        print("\nCondition Summary:")
        print("-" * 50)
        condition_stats = assignments_df['condition'].value_counts()
        for condition, count in condition_stats.items():
            print(f"{condition}: {count} participants")
        
        print("=" * 50)
        
        return assignments_df
    
    def process_consent_form(self, form_url: str, team_size: int = 3) -> pd.DataFrame:
        """
        Complete pipeline to process consent form and create team assignments.
        
        Args:
            form_url (str): URL of the consent form
            team_size (int): Target size for control teams (treatment teams will be team_size - 1)
            
        Returns:
            pd.DataFrame: DataFrame containing all assignments
        """
        # Get consented participants
        consented_participants = self.get_consented_participants(form_url)
        
        # Create team assignments
        assignments = self.create_team_assignments(consented_participants, team_size)
        
        # Save results
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = os.path.join(self.data_dir, f"team_assignments_{timestamp}.csv")
        assignments.to_csv(output_file, index=False)
        print(f"\nResults saved to: {output_file}")
        
        return assignments 