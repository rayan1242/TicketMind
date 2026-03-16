from pydantic import BaseModel


class JiraPushRequest(BaseModel):
    project_key: str
    ticket_ids: list[str]


class JiraPushResult(BaseModel):
    ticket_title: str
    jira_key: str | None
    success: bool
    error: str | None = None


class JiraProjectResponse(BaseModel):
    key: str
    name: str
    id: str


class JiraIssueResponse(BaseModel):
    key: str
    title: str
    description: str
    status: str
    assignee: str | None = None
    priority: str | None = None
