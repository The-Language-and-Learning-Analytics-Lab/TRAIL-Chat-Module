import os
import sys

# Add the project root directory to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, project_root)

from app.utils.forms_api import GoogleFormsAPI

def test_new_form():
    """Test creating and accessing a new form"""
    print("\n=== Testing with a new form ===")
    forms_api = GoogleFormsAPI()
    
    # Create a new form
    print("\nCreating new form...")
    form = forms_api.create_form(title="Test Form")
    print(f"Created form with ID: {form['formId']}")
    
    # Add a test question
    print("\nAdding test question...")
    forms_api.add_question(
        form_id=form['formId'],
        question_type='SHORT_ANSWER',
        question_text="What is your name?",
        required=True
    )
    
    # Try to get the form details
    print("\nGetting form details...")
    form_details = forms_api.get_form(form['formId'])
    print(f"Form title: {form_details.get('info', {}).get('title')}")
    
    # Try to get responses (should be empty)
    print("\nGetting form responses...")
    responses = forms_api.get_form_responses(form['formId'])
    print(f"Number of responses: {len(responses)}")
    
    return form['formId']

def test_existing_form(form_id):
    """Test accessing an existing form"""
    forms_api = GoogleFormsAPI()
    
    try:
        # Get form details
        form_details = forms_api.get_form(form_id)
        
        # Get responses
        responses = forms_api.get_form_responses(form_id)
        
        return {
            'form_details': form_details,
            'responses': responses
        }
                
    except Exception as e:
        return {'error': str(e)}

if __name__ == "__main__":
    # First test with a new form
    #new_form_id = test_new_form()
    
    # Example Google Forms URL
    form_url = "https://docs.google.com/forms/d/1x3J3QdS5r2BnDu1hYuy1fg0wZC83KPRmuFQkz5JtESc/edit#responses"
    
    # Extract form ID from URL
    forms_api = GoogleFormsAPI()
    existing_form_id = forms_api.extract_form_id(form_url)
    print(f"\nExtracted form ID from URL: {existing_form_id}")
    
    # Test with the existing form
    #print(test_existing_form(existing_form_id)['responses'])
    
    #print("\n=== Form ID Comparison ===")
    #print(f"New form ID format: {new_form_id}")
    #print(f"Existing form ID format: {existing_form_id}")

    # Example usage of responses_to_dataframe
    responses = forms_api.get_form_responses(existing_form_id)
    df = forms_api.responses_to_dataframe(responses)
    print(df)