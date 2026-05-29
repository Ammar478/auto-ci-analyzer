import os
import requests
import json
import yaml
from datetime import datetime
from dotenv import load_dotenv
from openai import OpenAI

# Load .env variables
load_dotenv()

# API Config
API_KEY = os.getenv("OPENAI_API_KEY", "ollama")
API_BASE = os.getenv("OPENAI_API_BASE", "http://localhost:11434/v1")
VERIFY_SSL = os.getenv("VERIFY_SSL", "true").lower() != "false"
GITLAB_API_URL = os.getenv("GITLAB_API_URL")
GITLAB_TOKEN = os.getenv("GITLAB_TOKEN")

HEADERS = {
    "PRIVATE-TOKEN": GITLAB_TOKEN
}

client = OpenAI(api_key=API_KEY, base_url=API_BASE)

def get_ci_file(project_id, branch):
    url = f"{GITLAB_API_URL}/projects/{project_id}/repository/files/.gitlab-ci.yml/raw"
    params = {"ref": branch}
    try:
        res = requests.get(url, headers=HEADERS, params=params, verify=VERIFY_SSL)
        if res.status_code == 200:
            return res.text
        else:
            print(f"❌ Failed to get .gitlab-ci.yml for project {project_id}: {res.status_code}")
    except Exception as e:
        print(f"❌ Error fetching CI file: {e}")
    return None

def extract_pipeline_details(yaml_str):
    try:
        parsed = yaml.safe_load(yaml_str)
        jobs = [k for k in parsed if isinstance(parsed[k], dict) and "script" in parsed[k]]
        stages = parsed.get("stages", [])
        details = {
            "Total Jobs": len(jobs),
            "Stages": stages,
            "Has Unit Tests": any("test" in job.lower() for job in jobs),
            "Has Test Report": any("reports" in parsed[job] for job in jobs if isinstance(parsed[job], dict)),
            "Has Coverage": any("coverage" in parsed[job] for job in jobs if isinstance(parsed[job], dict)),
            "Has Lint": any("lint" in job.lower() for job in jobs),
            "Has Security Job": any("sast" in job.lower() or "security" in job.lower() for job in jobs),
            "Has Retry": any("retry" in parsed[job] for job in jobs if isinstance(parsed[job], dict) and "deploy" in job.lower()),
            "Has Environments": [parsed[job].get("environment") for job in jobs if isinstance(parsed[job], dict) and "environment" in parsed[job]],
            "Has Manual Approval": any(parsed[job].get("when") == "manual" for job in jobs if isinstance(parsed[job], dict)),
        }
        return details
    except Exception as e:
        print(f"⚠️ Failed to parse YAML for details: {e}")
        return {}

def format_summary_section(details):
    def mark(val):
        return "✅" if val else "❌"

    envs = details["Has Environments"]
    summary = [
        "📊 **Summary**",
        f"- Total Jobs: {details['Total Jobs']}",
        f"- Stages: 🟢 {', '.join(details['Stages']) if details['Stages'] else 'Not defined'}",
        f"- Unit Tests: {mark(details['Has Unit Tests'])}",
        f"- Test Report: {mark(details['Has Test Report'])}",
        f"- Test Coverage: {mark(details['Has Coverage'])}",
        f"- Lint Step: {mark(details['Has Lint'])}",
        f"- Security Scan: {mark(details['Has Security Job'])}",
        f"- Retry Logic: {mark(details['Has Retry'])}",
        f"- Manual Approval Step: {mark(details['Has Manual Approval'])}",
        f"- Deployment Environments: {'✅ ' + ', '.join(envs) if envs else '❌ None'}",
    ]
    return "\n".join(summary)

def format_static_sections():
    return (
        "🚀 **1. Pipeline Performance**\n"
        "- Recommend using `cache:` to speed up builds\n"
        "- Use `retry:` on deploy jobs for resilience\n\n"
        "🛡 **2. Pipeline Security**\n"
        "- Use GitLab’s SAST template:\n"
        "  https://docs.gitlab.com/ee/user/application_security/sast/\n\n"
        "🧪 **3. Testing & Coverage**\n"
        "- Add `reports: junit` and `coverage:` keyword\n"
        "- Cobertura guide:\n"
        "  https://docs.gitlab.com/ci/testing/code_coverage/cobertura/\n\n"
        "🌐 **4. Deployment & Environments**\n"
        "- Define `environment:` for each deploy job\n"
        "- Use `when: manual` for production:\n"
        "  ```yaml\n"
        "  when: manual\n"
        "  environment: production\n"
        "  ```"
    )

def analyze_with_ollama(content, project_name, summary_text, static_sections):
    prompt = f"""You're a DevSecOps engineer.

Analyze this GitLab CI/CD pipeline:
- Identify 2-3 technical issues
- Suggest improvements
- Use bullet points only
- Add links to GitLab docs if needed

Pipeline:
{content}
"""
    try:
        response = client.chat.completions.create(
            model="codellama:instruct",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.2
        )
        result = response.choices[0].message.content
        timestamp = datetime.now().strftime("%Y-%m-%d")
        os.makedirs("outputs/results", exist_ok=True)
        output_path = f"outputs/results/{project_name.replace('/', '-')}-{timestamp}-ollama.md"
        with open(output_path, "w") as f:
            f.write(f"# CI/CD Review – project: {project_name} (via Ollama)\n\n")
            f.write(summary_text + "\n\n")
            f.write(static_sections + "\n\n")
            f.write("⚠️ **5. Issues & Recommendations (from AI)**\n\n")
            f.write(result)
        print(f"✅ Analysis saved to {output_path}")
    except Exception as e:
        print(f"❌ GPT Analysis failed: {e}")

def main():
    try:
        with open("configs/projects-to-analyze.json", "r") as f:
            projects = json.load(f)
    except FileNotFoundError:
        print("❌ Project list not found. Please run discover_projects.py first.")
        return

    for proj in projects:
        print(f"🔍 Analyzing project: {proj['name']}")
        ci_content = get_ci_file(proj["id"], proj["branch"])
        if ci_content:
            details = extract_pipeline_details(ci_content)
            summary = format_summary_section(details)
            sections = format_static_sections()
            analyze_with_ollama(ci_content, proj["path"], summary, sections)

if __name__ == "__main__":
    main()