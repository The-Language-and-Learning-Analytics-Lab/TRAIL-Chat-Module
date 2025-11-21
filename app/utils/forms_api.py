from google.oauth2.credentials import Credentials
from google.oauth2 import service_account
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
import os
import pickle
import json
from typing import Dict, List, Optional, Union
import pandas as pd

class GoogleFormsAPI:
    """A wrapper class for interacting with Google Forms API."""
    
    SCOPES = [
        'https://www.googleapis.com/auth/forms',
        'https://www.googleapis.com/auth/forms.responses.readonly',
        'https://www.googleapis.com/auth/forms.body.readonly',
        'https://www.googleapis.com/auth/drive.file'
    ]
    
    def __init__(self, token_path: str = 'token.pickle'):
        """
        Initialize the Google Forms API wrapper.
        
        Args:
            token_path (str): Path to store the token pickle file (only used for OAuth)
        """
        self.token_path = token_path
        self.service = self._get_forms_service()
    
    def _is_service_account(self, credentials_info: Dict) -> bool:
        """Check if the credentials are for a service account."""
        return 'type' in credentials_info and credentials_info['type'] == 'service_account'
    
    def _get_forms_service(self):
        """Get or refresh the Google Forms service."""
        credentials_info = None
        
        # First, try to get credentials from environment variable
        credentials_json = os.getenv('CREDENTIALS')
        if credentials_json:
            # Parse the credentials JSON from environment variable
            credentials_info = json.loads(credentials_json)
        else:
            # If not in environment variable, try to read from file
            credentials_file = os.getenv('CREDENTIALS_FILE', 'human-ai-teaming-457102-5fd81483dd4c.json')
            
            # Determine the actual file path
            if os.path.isabs(credentials_file):
                # Absolute path provided
                file_path = credentials_file
            else:
                # Relative path - try project root first, then current directory
                project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
                file_path = os.path.join(project_root, credentials_file)
                
                # If not found in project root, try current working directory
                if not os.path.exists(file_path):
                    file_path = credentials_file
            
            # Check if file exists
            if not os.path.exists(file_path):
                raise ValueError(
                    "CREDENTIALS environment variable not set and credentials file not found. "
                    f"Please set CREDENTIALS environment variable or place credentials file at: {file_path}"
                )
            
            # Read credentials from file
            try:
                with open(file_path, 'r') as f:
                    credentials_info = json.load(f)
            except Exception as e:
                raise ValueError(f"Error reading credentials file {file_path}: {str(e)}")
        
        # Check if it's a service account
        if self._is_service_account(credentials_info):
            # Use service account authentication
            credentials = service_account.Credentials.from_service_account_info(
                credentials_info, scopes=self.SCOPES)
            return build('forms', 'v1', credentials=credentials)
        else:
            # Use OAuth2 authentication
            creds = None
            
            # Load existing token if available
            if os.path.exists(self.token_path):
                with open(self.token_path, 'rb') as token:
                    creds = pickle.load(token)
            
            # Refresh token if expired
            if not creds or not creds.valid:
                if creds and creds.expired and creds.refresh_token:
                    creds.refresh(Request())
                else:
                    # Create flow from credentials info
                    flow = InstalledAppFlow.from_client_config(
                        credentials_info, self.SCOPES)
                    # Use the default redirect URI for desktop applications
                    creds = flow.run_local_server(port=0)
                
                # Save the token
                with open(self.token_path, 'wb') as token:
                    pickle.dump(creds, token)
            
            return build('forms', 'v1', credentials=creds)
    
    def create_form(self, title: str) -> Dict:
        """
        Create a new Google Form with just a title.
        
        Args:
            title (str): Title of the form
            
        Returns:
            Dict: Created form object
        """
        form = {
            'info': {
                'title': title
            }
        }
        
        result = self.service.forms().create(body=form).execute()
        return result
    
    def update_form_info(self, form_id: str, description: str = "") -> Dict:
        """
        Update a form's description using batchUpdate.
        
        Args:
            form_id (str): The ID of the form
            description (str): Description of the form
            
        Returns:
            Dict: Updated form object
        """
        requests = [
            {
                'updateFormInfo': {
                    'info': {
                        'description': description
                    },
                    'updateMask': 'description'
                }
            }
        ]
        
        body = {'requests': requests}
        result = self.service.forms().batchUpdate(formId=form_id, body=body).execute()
        return result
    
    def add_question(self, form_id: str, question_type: str, question_text: str, required: bool = True, options: List[str] = None) -> Dict:
        """Add a question to an existing form."""
        question_item = {
            "createItem": {
                "item": {
                    "title": question_text,
                    "questionItem": {
                        "question": {
                            "required": required
                        }
                    }
                },
                "location": {
                    "index": 0
                }
            }
        }

        if question_type == "SHORT_ANSWER":
            question_item["createItem"]["item"]["questionItem"]["question"]["textQuestion"] = {}
        elif question_type == "MULTIPLE_CHOICE":
            question_item["createItem"]["item"]["questionItem"]["question"]["choiceQuestion"] = {
                "type": "RADIO",
                "options": [{"value": option} for option in options]
            }

        body = {
            "requests": [question_item]
        }

        result = self.service.forms().batchUpdate(formId=form_id, body=body).execute()
        return result
    
    def get_form(self, form_id: str) -> Dict:
        """
        Get a form by its ID.
        
        Args:
            form_id (str): The ID of the form
            
        Returns:
            Dict: Form object
        """
        return self.service.forms().get(formId=form_id).execute()
    
    def get_form_responses(self, form_id: str) -> List[Dict]:
        """
        Get all responses for a form.
        
        Args:
            form_id (str): The ID of the form
            
        Returns:
            List[Dict]: List of form responses
        """
        responses = self.service.forms().responses().list(
            formId=form_id
        ).execute()
        
        return responses.get('responses', [])
    
    def responses_to_dataframe(self, responses: List[Dict]) -> pd.DataFrame:
        """
        Convert form responses to a pandas DataFrame.
        
        Args:
            responses (List[Dict]): List of form responses from get_form_responses()
            
        Returns:
            pd.DataFrame: DataFrame containing the form responses
        """
        if not responses:
            return pd.DataFrame()
            
        # Extract data for each response
        data = []
        for response in responses:
            row = {
                'response_id': response.get('responseId'),
                'create_time': response.get('createTime'),
                'last_submitted_time': response.get('lastSubmittedTime'),
                'respondent_email': response.get('respondentEmail')
            }
            
            # Add answers to the row
            answers = response.get('answers', {})
            for question_id, answer in answers.items():
                # Handle different answer types
                if 'textAnswers' in answer:
                    row[f'q_{question_id}'] = answer['textAnswers']['answers'][0]['value']
                elif 'choiceAnswers' in answer:
                    row[f'q_{question_id}'] = answer['choiceAnswers']['answers'][0]['value']
                # Add more answer type handling as needed
            
            data.append(row)
            
        return pd.DataFrame(data)
    
    def delete_form(self, form_id: str) -> None:
        """
        Delete a form.
        
        Args:
            form_id (str): The ID of the form to delete
        """
        self.service.forms().delete(formId=form_id).execute()

    @staticmethod
    def extract_form_id(form_url: str) -> str:
        """
        Extract the form ID from a Google Forms URL.
        
        Args:
            form_url (str): The Google Forms URL (e.g., https://docs.google.com/forms/d/1LwM8lBvatlVZWQiiG0qQEulGvhTyrF6X8wwIFlsWBxc/edit#responses)
            
        Returns:
            str: The form ID
            
        Raises:
            ValueError: If the URL is not a valid Google Forms URL or form ID cannot be extracted
        """
        # Handle URLs with /edit or /view or /responses
        if '/forms/d/' in form_url:
            # Split by '/' and get the part after the form ID
            parts = form_url.split('/forms/d/')[1].split('/')
            form_id = parts[0]
            return form_id
        # Handle direct form IDs
        elif form_url.strip().isalnum():
            return form_url.strip()
        else:
            raise ValueError("Invalid Google Forms URL or form ID format")