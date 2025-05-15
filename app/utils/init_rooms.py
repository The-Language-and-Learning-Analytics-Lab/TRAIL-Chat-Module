#"METHOD TO PRELOAD ROOMS FROM CSV SO THAT WE CAN CREATE ROOMS AHEAD OF TIME 
import csv
import uuid

from ..utils import create_pipeline, create_room_dict

email_to_user_info = {}
team_to_room_id = {}

def preload_rooms_from_csv(csv_path, active_rooms, email_to_user_info, team_to_room_id):

    with open(csv_path, newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            team_id = row['team_id'].strip()

            email = row['respondent_email'].strip()
            nickname = row['nickname'].strip()
            email_to_user_info[email] = {
                'nickname': nickname,
                'team_id': team_id
            }

            if team_id not in team_to_room_id:
                # Create a room for this team
                room_id = str(uuid.uuid4())
                pipeline = create_pipeline()
                if not pipeline:
                    raise RuntimeError(f"Failed to create pipeline for team {team_id}")
                condition = row.get('condition', '')  
                room_name = f"Team {team_id} ({condition})"
                active_rooms[room_id] = create_room_dict(room_name, pipeline)
                team_to_room_id[team_id] = room_id
       