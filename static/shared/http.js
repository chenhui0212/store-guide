// FastAPI 的业务异常也返回 HTTP 200，需要同时检查 code。
export async function request(url, options = {}, accept = data => data.code === "success") {
  if ((options.method ?? "GET") === "GET" && !options.signal) {
    options = {...options, signal: AbortSignal.timeout(8000)};
  }
  const response = await fetch(url, options);
  const data = response.ok ? await response.json() : await response.json().catch(() => null);
  if (!response.ok || !data || !accept(data)) {
    const error = new Error(data?.message || "请求失败，请重试。");
    error.code = data?.code;
    error.status = response.status;
    throw error;
  }
  return data;
}
