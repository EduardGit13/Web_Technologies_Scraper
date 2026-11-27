import os
import json
import string
import requests

RULES_DIR = "rules"
BASE_URL = "https://raw.githubusercontent.com/enthec/webappanalyzer/main/src/technologies"

def download_rules():
    os.makedirs(RULES_DIR, exist_ok=True)
    
    filenames = ["_.json"] + [f"{letter}.json" for letter in string.ascii_lowercase]
    all_technologies = {}

    print("Downloading technology fingerprint rules...")
    for filename in filenames:
        url = f"{BASE_URL}/{filename}"
        response = requests.get(url)
        if response.status_code == 200:
            data = response.json()
            all_technologies.update(data)
            print(f"Loaded {filename} ({len(data)} rules)")
        else:
            print(f"Failed to load {filename}: HTTP {response.status_code}")

    output_path = os.path.join(RULES_DIR, "technologies.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_technologies, f, indent=2)

    print(f"\nDone! Saved {len(all_technologies)} total technology rules to {output_path}")

if __name__ == "__main__":
    download_rules()