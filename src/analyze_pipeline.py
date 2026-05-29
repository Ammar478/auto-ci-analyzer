import os
import requests
import json
from datetime import datetime
from openai import OpenAI
from dotenv import load_dotenv

# Load .env variables
load_dotenv()

# Config
GITLAB_API_URL = os.getenv("GITLAB_API_URL")
API_TOKEN = os.getenv("GITLAB_TOKEN")
GPT_API_KEY = os.getenv("OPENAI_API_KEY")
VERIFY_SSL = os.getenv("VERIFY_SSL", "true").lower() != "false"

HEADERS = {
    "PRIVATE-TOKEN": API_TOKEN
}

# Initialize OpenAI client
client = OpenAI(api_key=GPT_API_KEY)

def get_ci_file(project_id, branch):
    url = f"{GITLAB_API_URL}/projects/{project_id}/repository/files/.gitlab-ci.yml/raw"
    params = {"ref": branch}
    res = requests.get(url, headers=HEADERS, params=params, verify=VERIFY_SSL)
    if res.status_code == 200:
        return res.text
    else:
        print(f"❌ Failed to get .gitlab-ci.yml for project {project_id}: {res.status_code}")
        return None

def analyze_with_gpt(content, project_name):
    prompt = f"""You're a senior DevSecOps engineer.

Please review this GitLab CI/CD pipeline and return:
- 2-3 technical issues (performance, security, structure)
- 2 suggestions to improve it
- 1 missing best practice if any

Respond only in bullet points. No explanations.

Here is the pipeline content:
{content}
"""
    try:
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2
        )
        result = response.choices[0].message.content
        timestamp = datetime.now().strftime("%Y-%m-%d")
        output_path = f"outputs/results/{project_name.replace('/', '-')}-{timestamp}.md"
        with open(output_path, "w") as f:
            f.write(f"# CI/CD Review – project: {project_name}\n\n")
            f.write(result)
        print(f"✅ Analysis saved to {output_path}")
    except Exception as e:
        error_msg = str(e)
        if "insufficient_quota" in error_msg:
            print("❌ OpenAI API Quota Exceeded!")
            print("Please follow these steps:")
            print("1. Go to https://platform.openai.com/account/billing")
            print("2. Add a payment method to your account")
            print("3. Set up billing limits if needed")
            print("\nError details:", error_msg)
        else:
            print(f"❌ GPT Analysis failed: {error_msg}")

def main():
    with open("configs/projects-to-analyze.json", "r") as f:
        projects = json.load(f)

    for proj in projects:
        print(f"🔍 Analyzing project: {proj['name']}")
        ci_content = get_ci_file(proj["id"], proj["branch"])
        if ci_content:
            analyze_with_gpt(ci_content, proj["path"])

if __name__ == "__main__":
    main()