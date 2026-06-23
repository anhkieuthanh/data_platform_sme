import os
import requests

DAGSTER_URL = os.getenv("DAGSTER_URL", "http://dagster-webserver:3000")

def reload_dagster_workspace():
    """Gửi yêu cầu reload repository location sang Dagster qua GraphQL API."""
    url = f"{DAGSTER_URL}/graphql"
    query = """
    mutation {
      reloadRepositoryLocation(repositoryLocationName: "repository.py") {
        ... on WorkspaceLocationEntry {
          name
          loadStatus
        }
        ... on RepositoryLocationNotFound {
          message
        }
        ... on PythonError {
          message
          stack
        }
      }
    }
    """
    try:
        response = requests.post(url, json={"query": query})
        if response.status_code == 200:
            result = response.json()
            if "errors" in result:
                print(f"[Dagster] GraphQL errors during reload: {result['errors']}")
                return False
            data = result.get("data", {}).get("reloadRepositoryLocation", {})
            status = data.get("loadStatus")
            print(f"[Dagster] Workspace reload status: {status}")
            return status == "LOADED"
        else:
            print(f"[Dagster] Workspace reload HTTP error: {response.status_code} - {response.text}")
    except Exception as e:
        print(f"[Dagster] Exception during workspace reload: {str(e)}")
    return False
