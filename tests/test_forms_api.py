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
    print("\n=== Testing with existing form ===")
    forms_api = GoogleFormsAPI()
    
    # Try to get the form details
    print("\nGetting form details...")
    try:
        form_details = forms_api.get_form(form_id)
        print(f"Form title: {form_details.get('info', {}).get('title')}")
        
        # Try to get responses
        print("\nGetting form responses...")
        responses = forms_api.get_form_responses(form_id)
        print(f"Number of responses: {len(responses)}")
        
        # Print each response
        for i, response in enumerate(responses, 1):
            print(f"\nResponse #{i}:")
            respondent_email = response.get('respondentEmail', 'Anonymous')
            print(f"From: {respondent_email}")
            print(f"Submitted at: {response.get('createTime', 'Unknown')}")
            
            for answer in response.get('answers', {}).values():
                question_id = answer.get('questionId')
                question_text = next(
                    (item.get('title') for item in form_details.get('items', [])
                     if item.get('questionItem', {}).get('question', {}).get('questionId') == question_id),
                    f"Question {question_id}"
                )
                
                if 'textAnswers' in answer:
                    value = answer['textAnswers']['answers'][0]['value']
                elif 'choiceAnswers' in answer:
                    value = answer['choiceAnswers']['answers'][0]['value']
                else:
                    value = "No answer"
                    
                print(f"Q: {question_text}")
                print(f"A: {value}")
                
    except Exception as e:
        print(f"Error: {str(e)}")

if __name__ == "__main__":
    # First test with a new form
    new_form_id = test_new_form()
    
    # Example Google Forms URL
    form_url = "https://docs.google.com/forms/d/1LwM8lBvatlVZWQiiG0qQEulGvhTyrF6X8wwIFlsWBxc/edit#responses"
    
    # Extract form ID from URL
    forms_api = GoogleFormsAPI()
    existing_form_id = forms_api.extract_form_id(form_url)
    print(f"\nExtracted form ID from URL: {existing_form_id}")
    
    # Test with the existing form
    test_existing_form(existing_form_id)
    
    print("\n=== Form ID Comparison ===")
    print(f"New form ID format: {new_form_id}")
    print(f"Existing form ID format: {existing_form_id}")