import requests
import json

class GoogleTaskService:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')

    def get_token(self, code: str) -> dict:
        url = f"{self.base_url}/gettoken"
        return self._request("GET", url, params={"code": code})

    def create_task(self, task_list_id: str, access_token: str, task_json: dict) -> dict:
        url = f"{self.base_url}/createtask"
        return self._request("POST", url, params={
            "taskListId": task_list_id,
            "accessToken": access_token
        }, json=task_json)

    def update_task(self, task_list_id: str, task_id: str, access_token: str, task_json: dict) -> dict:
        url = f"{self.base_url}/updatetask"
        return self._request("PATCH", url, params={
            "taskListId": task_list_id,
            "taskId": task_id,
            "accessToken": access_token
        }, json=task_json)

    def delete_task(self, task_list_id: str, task_id: str, access_token: str) -> dict:
        url = f"{self.base_url}/deletetask"
        return self._request("DELETE", url, params={
            "taskListId": task_list_id,
            "taskId": task_id,
            "accessToken": access_token
        })

    def _request(self, method: str, url: str, **kwargs) -> dict:
        try:
            # Add timeout of 30 seconds to prevent long-hanging requests
            kwargs['timeout'] = 30
            response = requests.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()
        except requests.Timeout:
            return {"error": "Request timed out", "code": -32001}
        except requests.RequestException as e:
            return {"error": str(e)}
