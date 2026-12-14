import requests
import json
import os

API_URL = "http://localhost:11434/api/generate"
MODEL_NAME = "qwen2.5-coder:14b"
TASKS_FILE = "tasks.json"


def generate_tasks(prompt):
    payload = {
        "model": MODEL_NAME,
        "prompt": f"Break this goal into simple tasks:\n{prompt}\nReturn only tasks separated by newline.",
        "stream": False,
    }

    try:
        response = requests.post(API_URL, json=payload)
        response.raise_for_status()

        tasks_data = response.json().get("response", "")

        if not tasks_data.strip():
            print("No tasks generated.")
            return []

        # Convert plain text → list of tasks
        tasks = [t.strip() for t in tasks_data.split("\n") if t.strip()]

        return tasks

    except requests.exceptions.RequestException as e:
        print(f"❌ Request failed: {e}")
        return []


def save_tasks(tasks):
    existing = []

    if os.path.exists(TASKS_FILE):
        try:
            with open(TASKS_FILE, "r") as file:
                existing = json.load(file)
        except:
            existing = []

    existing.extend(tasks)

    with open(TASKS_FILE, "w") as file:
        json.dump(existing, file, indent=2)

    print("✅ Tasks saved successfully.")


def load_tasks():
    if not os.path.exists(TASKS_FILE):
        return []

    try:
        with open(TASKS_FILE, "r") as file:
            return json.load(file)
    except:
        return []


def view_tasks():
    tasks = load_tasks()

    if not tasks:
        print("No tasks available.")
        return

    print("\n📋 Your Tasks:")
    for i, task in enumerate(tasks, start=1):
        print(f"{i}. {task}")


def main():
    while True:
        print("\n==== TODO APP ====")
        print("1. Generate and Save Tasks")
        print("2. View Tasks")
        print("3. Exit")

        choice = input("Enter your choice: ")

        if choice == "1":
            goal = input("Enter your goal: ")
            tasks = generate_tasks(goal)

            if tasks:
                save_tasks(tasks)
            else:
                print("⚠️ No tasks generated.")

        elif choice == "2":
            view_tasks()

        elif choice == "3":
            print("👋 Exiting...")
            break

        else:
            print("❌ Invalid choice. Try again.")


if __name__ == "__main__":
    main()
