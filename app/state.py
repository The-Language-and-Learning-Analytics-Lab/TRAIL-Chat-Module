from app.utils.init_rooms import preload_rooms_from_csv

active_rooms = {}
email_to_user_info = {}
team_to_room_id = {}

def initialize_rooms():
    preload_rooms_from_csv(
        csv_path='path/to/team_assignment.csv',
        active_rooms=active_rooms,
        email_to_user_info=email_to_user_info,
        team_to_room_id=team_to_room_id
    )
