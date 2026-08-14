import json
import os

# Get absolute path to project root
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
JSON_FILE = os.path.join(DATA_DIR, "users.json")


def load_users():
    if os.path.exists(JSON_FILE):
        with open(JSON_FILE, "r") as file:
            return json.load(file)
    return {}


def save_users(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(JSON_FILE, "w") as file:
        json.dump(data, file, indent=4)
