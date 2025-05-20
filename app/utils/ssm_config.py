import boto3
import os
from typing import Dict
import logging

logger = logging.getLogger(__name__)

def get_ssm_client():
    """Get SSM client with proper region"""
    return boto3.client('ssm', region_name=os.getenv('AWS_REGION', 'us-west-2'))

def get_parameters_from_ssm(prefix: str = '/flask-app') -> Dict[str, str]:
    """Retrieve parameters from SSM Parameter Store"""
    try:
        ssm = get_ssm_client()
        params = {}
        next_token = None
        
        while True:
            # Prepare the request parameters
            request_params = {
                'Path': prefix,
                'WithDecryption': True,
                'Recursive': True
            }
            
            # Add NextToken if we have one
            if next_token:
                request_params['NextToken'] = next_token
            
            # Get parameters
            response = ssm.get_parameters_by_path(**request_params)
            
            # Process parameters
            for param in response['Parameters']:
                key = param['Name'].split('/')[-1]
                value = param['Value']
                params[key] = value
            
            # Check if there are more parameters to fetch
            next_token = response.get('NextToken')
            if not next_token:
                break
            
        return params
    except Exception as e:
        logger.error(f"Error retrieving parameters from SSM: {str(e)}")
        return {}

def load_ssm_parameters(prefix: str = '/flask-app') -> None:
    """Load parameters from SSM into environment variables"""
    params = get_parameters_from_ssm(prefix)
    print("Loaded parameters from SSM:", list(params.keys()))  # Print just the keys for clarity
    for key, value in params.items():
        os.environ[key] = value 