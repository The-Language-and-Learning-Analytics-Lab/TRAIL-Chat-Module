import os
import sys
import unittest
from unittest.mock import Mock, patch
import pandas as pd

# Add the project root directory to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, project_root)

from app.utils.consent_pipeline import ConsentProcessor
from app.utils.forms_api import GoogleFormsAPI

class TestConsentProcessor(unittest.TestCase):
    def setUp(self):
        """Set up test fixtures."""
        # Create a mock GoogleFormsAPI
        self.mock_forms_api = Mock(spec=GoogleFormsAPI)
        self.processor = ConsentProcessor(forms_api=self.mock_forms_api)
        
        # Sample form URL and ID
        self.form_url = "https://docs.google.com/forms/d/1x3J3QdS5r2BnDu1hYuy1fg0wZC83KPRmuFQkz5JtESc/edit#responses"
        self.form_id = "1x3J3QdS5r2BnDu1hYuy1fg0wZC83KPRmuFQkz5JtESc"
        
        # Sample form responses
        self.sample_responses = [
            {
                'responseId': '1',
                'createTime': '2024-01-01T00:00:00Z',
                'lastSubmittedTime': '2024-01-01T00:00:00Z',
                'respondentEmail': 'participant1@example.com',
                'answers': {
                    '0': {
                        'textAnswers': {
                            'answers': [{'value': 'Yes'}]
                        }
                    }
                }
            },
            {
                'responseId': '2',
                'createTime': '2024-01-01T00:00:00Z',
                'lastSubmittedTime': '2024-01-01T00:00:00Z',
                'respondentEmail': 'participant2@example.com',
                'answers': {
                    '0': {
                        'textAnswers': {
                            'answers': [{'value': 'No'}]
                        }
                    }
                }
            },
            {
                'responseId': '3',
                'createTime': '2024-01-01T00:00:00Z',
                'lastSubmittedTime': '2024-01-01T00:00:00Z',
                'respondentEmail': 'participant3@example.com',
                'answers': {
                    '0': {
                        'textAnswers': {
                            'answers': [{'value': 'Yes'}]
                        }
                    }
                }
            }
        ]
        
        # Sample DataFrame from responses
        self.sample_df = pd.DataFrame({
            'response_id': ['1', '2', '3'],
            'create_time': ['2024-01-01T00:00:00Z'] * 3,
            'last_submitted_time': ['2024-01-01T00:00:00Z'] * 3,
            'respondent_email': ['participant1@example.com', 'participant2@example.com', 'participant3@example.com'],
            'q_0': ['Yes', 'No', 'Yes']
        })
        
        # Set up mock responses
        self.mock_forms_api.extract_form_id.return_value = self.form_id
        self.mock_forms_api.get_form_responses.return_value = {'responses': self.sample_responses}
        self.mock_forms_api.responses_to_dataframe.return_value = self.sample_df

    def test_get_consented_participants(self):
        """Test getting consented participants from form responses."""
        # Call the method
        result = self.processor.get_consented_participants(self.form_url)
        
        # Verify API calls
        self.mock_forms_api.extract_form_id.assert_called_once_with(self.form_url)
        self.mock_forms_api.get_form_responses.assert_called_once_with(self.form_id)
        self.mock_forms_api.responses_to_dataframe.assert_called_once()
        
        # Verify result
        self.assertEqual(len(result), 2)  # Should have 2 participants who answered 'Yes'
        self.assertTrue(all(result['q_0'].str.lower() == 'yes'))
        self.assertIn('participant1@example.com', result['respondent_email'].values)
        self.assertIn('participant3@example.com', result['respondent_email'].values)
        self.assertNotIn('participant2@example.com', result['respondent_email'].values)

    def test_get_consented_participants_no_consent(self):
        """Test getting consented participants when no one has consented."""
        # Modify mock to return DataFrame with no 'Yes' responses
        no_consent_df = self.sample_df.copy()
        no_consent_df['q_0'] = ['No', 'No', 'No']
        self.mock_forms_api.responses_to_dataframe.return_value = no_consent_df
        
        # Verify that ValueError is raised
        with self.assertRaises(ValueError) as context:
            self.processor.get_consented_participants(self.form_url)
        self.assertEqual(str(context.exception), "No participants found who consented")

    def test_create_team_assignments(self):
        """Test creating team assignments for consented participants."""
        # Get consented participants
        consented_participants = self.processor.get_consented_participants(self.form_url)
        
        # Create team assignments
        team_size = 2
        result = self.processor.create_team_assignments(consented_participants, team_size)
        
        # Verify result structure
        self.assertEqual(len(result), 2)  # Should have 2 participants
        self.assertTrue(all(col in result.columns for col in ['respondent_email', 'team_id', 'condition']))
        
        # Verify team assignments
        team_ids = result['team_id'].unique()
        self.assertTrue(len(team_ids) <= 2)  # Should have at most 2 teams for 2 participants
        
        # Verify condition assignments
        conditions = result['condition'].unique()
        self.assertTrue(all(cond in ['control', 'treatment'] for cond in conditions))

    def test_process_consent_form(self):
        """Test the complete consent form processing pipeline."""
        # Process the form
        team_size = 2
        result = self.processor.process_consent_form(self.form_url, team_size)
        
        # Verify result structure
        self.assertEqual(len(result), 2)  # Should have 2 participants
        self.assertTrue(all(col in result.columns for col in ['respondent_email', 'team_id', 'condition']))
        
        # Verify that all participants are from consented list
        consented_emails = self.sample_df[self.sample_df['q_0'].str.lower() == 'yes']['respondent_email'].values
        self.assertTrue(all(email in consented_emails for email in result['respondent_email']))

if __name__ == '__main__':
    unittest.main() 