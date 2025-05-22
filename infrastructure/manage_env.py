#!/usr/bin/env python3
import boto3
import argparse
import json
import os
from typing import Dict

def get_ssm_client():
    return boto3.client('ssm')

def upload_env_file(env_file: str, prefix: str = '/flask-app'):
    """Upload environment variables from a .env file to Parameter Store"""
    ssm = get_ssm_client()
    
    # Read .env file
    env_vars = {}
    with open(env_file, 'r') as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith('#'):
                key, value = line.split('=', 1)
                env_vars[key.strip()] = value.strip()
    
    # Upload to Parameter Store
    for key, value in env_vars.items():
        param_name = f"{prefix}/{key}"
        try:
            ssm.put_parameter(
                Name=param_name,
                Value=value,
                Type='SecureString',
                Overwrite=True
            )
            print(f"Uploaded {key}")
        except Exception as e:
            print(f"Error uploading {key}: {str(e)}")

def download_env_file(output_file: str, prefix: str = '/flask-app'):
    """Download environment variables from Parameter Store to a .env file"""
    ssm = get_ssm_client()
    
    try:
        # Get all parameters under the prefix
        response = ssm.get_parameters_by_path(
            Path=prefix,
            WithDecryption=True,
            Recursive=True
        )
        
        # Write to .env file
        with open(output_file, 'w') as f:
            for param in response['Parameters']:
                key = param['Name'].split('/')[-1]
                value = param['Value']
                f.write(f"{key}={value}\n")
        
        print(f"Downloaded environment variables to {output_file}")
    except Exception as e:
        print(f"Error downloading parameters: {str(e)}")

def main():
    parser = argparse.ArgumentParser(description='Manage environment variables in AWS Parameter Store')
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')
    
    # Upload command
    upload_parser = subparsers.add_parser('upload', help='Upload .env file to Parameter Store')
    upload_parser.add_argument('env_file', help='Path to .env file')
    upload_parser.add_argument('--prefix', default='/flask-app', help='Parameter Store prefix')
    
    # Download command
    download_parser = subparsers.add_parser('download', help='Download parameters to .env file')
    download_parser.add_argument('output_file', help='Path to output .env file')
    download_parser.add_argument('--prefix', default='/flask-app', help='Parameter Store prefix')
    
    args = parser.parse_args()
    
    if args.command == 'upload':
        upload_env_file(args.env_file, args.prefix)
    elif args.command == 'download':
        download_env_file(args.output_file, args.prefix)
    else:
        parser.print_help()

if __name__ == '__main__':
    main() 