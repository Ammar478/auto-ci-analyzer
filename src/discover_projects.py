import os
import requests
import json
from dotenv import load_dotenv
from functools import lru_cache
from concurrent.futures import ThreadPoolExecutor, as_completed
from tenacity import retry, stop_after_attempt, wait_exponential
import logging
from typing import Dict, Any, List

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

GITLAB_API_URL = os.getenv("GITLAB_API_URL")
GITLAB_TOKEN = os.getenv("GITLAB_TOKEN")
VERIFY_SSL = os.getenv("VERIFY_SSL", "true").lower() != "false"
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))
CONCURRENT_REQUESTS = int(os.getenv("CONCURRENT_REQUESTS", "5"))

HEADERS = {
    "PRIVATE-TOKEN": GITLAB_TOKEN
}

class GitLabAPI:
    def __init__(self, base_url: str, headers: Dict[str, str], verify_ssl: bool):
        self.base_url = base_url
        self.headers = headers
        self.verify_ssl = verify_ssl
        self.session = requests.Session()
        self.session.headers.update(headers)

    @retry(stop=stop_after_attempt(MAX_RETRIES), wait=wait_exponential(multiplier=1, min=4, max=10))
    def _make_request(self, endpoint: str, params: Dict = None) -> Any:
        """Make a GitLab API request with retry logic."""
        try:
            url = f"{self.base_url}{endpoint}"
            response = self.session.get(url, params=params, verify=self.verify_ssl)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {e}")
            raise

    def get_paginated_data(self, endpoint: str, params: Dict = None) -> List[Dict]:
        """Get all pages of paginated data."""
        # Create a cache key based on endpoint and params
        cache_key = f"{endpoint}_{str(sorted(params.items()) if params else '')}"
        
        # Use a dictionary cache instead of lru_cache
        if not hasattr(self, '_cache'):
            self._cache = {}
        
        if cache_key in self._cache:
            return self._cache[cache_key]
            
        all_data = []
        page = 1
        while True:
            page_params = {**params, "page": page, "per_page": 100} if params else {"page": page, "per_page": 100}
            data = self._make_request(endpoint, page_params)
            if not data:
                break
            all_data.extend(data)
            page += 1
        
        self._cache[cache_key] = all_data
        return all_data

    @lru_cache(maxsize=256)
    def check_pipeline_config(self, project_id: int, branch: str) -> bool:
        """Check if project has pipeline configuration."""
        try:
            endpoint = f"/projects/{project_id}/repository/files/.gitlab-ci.yml"
            params = {"ref": branch}
            response = self.session.head(f"{self.base_url}{endpoint}", params=params, verify=self.verify_ssl)
            return response.status_code == 200
        except requests.exceptions.RequestException:
            return False

def process_project(project: Dict, api: GitLabAPI) -> Dict:
    """Process a single project."""
    return {
        "id": project["id"],
        "name": project["name"],
        "path": project["path_with_namespace"],
        "branch": project["default_branch"],
        "has_pipeline": api.check_pipeline_config(project["id"], project["default_branch"])
    }

def process_group(group_id: int, api: GitLabAPI) -> Dict:
    """Process a group and its subgroups."""
    group_entry = {
        "group_id": group_id,
        "projects_outside_subgroups": [],
        "subgroups": []
    }

    # Process top-level projects
    projects = api.get_paginated_data(f"/groups/{group_id}/projects", {"include_subgroups": "false"})
    with ThreadPoolExecutor(max_workers=CONCURRENT_REQUESTS) as executor:
        futures = [executor.submit(process_project, proj, api) for proj in projects]
        for future in as_completed(futures):
            try:
                project_data = future.result()
                group_entry["projects_outside_subgroups"].append(project_data)
            except Exception as e:
                logger.error(f"Error processing project: {e}")

    # Process subgroups
    subgroups = api.get_paginated_data(f"/groups/{group_id}/subgroups")
    for subgroup in subgroups:
        subgroup_entry = {
            "name": subgroup["name"],
            "id": subgroup["id"],
            "projects": []
        }
        subgroup_projects = api.get_paginated_data(f"/groups/{subgroup["id"]}/projects", {"include_subgroups": "false"})
        
        with ThreadPoolExecutor(max_workers=CONCURRENT_REQUESTS) as executor:
            futures = [executor.submit(process_project, proj, api) for proj in subgroup_projects]
            for future in as_completed(futures):
                try:
                    project_data = future.result()
                    subgroup_entry["projects"].append(project_data)
                except Exception as e:
                    logger.error(f"Error processing subgroup project: {e}")

        group_entry["subgroups"].append(subgroup_entry)

    return group_entry

def discover_all_groups():
    """Discover and process all groups and their projects."""
    api = GitLabAPI(GITLAB_API_URL, HEADERS, VERIFY_SSL)
    
    # Get all top-level groups
    top_groups = api.get_paginated_data("/groups", {"top_level_only": "true"})
    
    # Process groups concurrently
    results = []
    with ThreadPoolExecutor(max_workers=CONCURRENT_REQUESTS) as executor:
        futures = [executor.submit(process_group, group["id"], api) for group in top_groups]
        for future in as_completed(futures):
            try:
                group_data = future.result()
                results.append({
                    "group_name": next(g["name"] for g in top_groups if g["id"] == group_data["group_id"]),
                    **group_data
                })
            except Exception as e:
                logger.error(f"Error processing group: {e}")

    # Save results
    os.makedirs("configs", exist_ok=True)
    with open("configs/projects-baseline.json", "w") as f:
        json.dump(results, f, indent=2)

    logger.info("✅ All group discovery complete. Output saved to configs/projects-baseline.json")

if __name__ == "__main__":
    discover_all_groups()