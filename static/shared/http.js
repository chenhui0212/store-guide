// FastAPI 的业务异常也返回 HTTP 200，需要同时检查 code。
export async function request(url, options = {}, accept = data => data.code === "success") {
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok || !accept(data)) {
    const error = new Error(data.message || "请求失败，请重试。");
    error.code = data.code;
    throw error;
  }
  return data;
}
