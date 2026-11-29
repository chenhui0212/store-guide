from pydantic import BaseModel


class ApiResponse(BaseModel):
    code: str = "success"
    message: str = "操作成功"
